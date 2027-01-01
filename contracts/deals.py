#!/usr/bin/env python3
"""Every deal that got picked up on REX and NGPL: who, from, to, volume, dates, price.

Reads the baseline files in raw/ plus one file per daily check in raw/daily/YYYY-MM-DD.txt and
writes data/deals.csv and data/checks.csv. Importing build.py also rebuilds the drop-off tables.
Run: python3 contracts/deals.py

A daily file holds the same lines as the baseline files, each with a prefix:
  RF|REX firm   RR|REX release   NF|NGPL firm   NP|NGPL firm rate   NR|NGPL release   ok|RF,RR,NF,NR (sources read)
"""
import csv, re
from calendar import monthrange
from datetime import date, timedelta
from build import RAW, OUT, PT, TY, company, d6, d10, lines, newest, unreadable

BASE = date(2027, 1, 1)
AMEREN = 'UNION ELECTRIC COMPANY, D/B/A/ AMEREN MISSOURI'
src = {'RF': 'rex_firm_trans', 'RR': 'rex_releases', 'NF': 'ngpl_firm_trans', 'NP': 'ngpl_firm_rates', 'NR': 'ngpl_releases'}
feed, checks = [], [dict(date=BASE, sources='RF,RR,NF,NR')]
for p, stem in src.items():
    feed += [(BASE, p, l) for l in lines(newest(stem)) if l[0] != '#']
for f in sorted((RAW / 'daily').glob('2*.txt')):
    day = date.fromisoformat(f.stem)
    for l in filter(None, f.read_text().strip().split('\n')):
        p, l = l.split('|', 1)
        if p == 'ok': checks.append(dict(date=day, sources=l))
        else: feed.append((day, p, l))

PER_DAY = 12 / 365
def dim(d): return monthrange(d.year, d.month)[1]
# A reservation rate is a charge per month. REX's one-day deals come out at whole cents only when it is divided by the
# days in that month (10.23 in December = $0.33), so deals inside one calendar month use that; longer ones use 12/365.
def per_day(a, b): return 1 / dim(a) if a and (a.year, a.month) == (b.year, b.month) else PER_DAY
def winter(d): return d.month in (11, 12, 1, 2, 3)
def nm(pipe, L): return ' + '.join(dict.fromkeys(PT[pipe][x][0] for x in L))
def area(pipe, L):
    a = [PT[pipe][x][1] for x in L]; return max(a, key=a.count) if a else ''
def days_in(a, b): return (b - a).days + 1

deals, rates = {}, {}
def put(seen, pipe, type_, k, posted, status, ship, start, end, qty, rec, dlv, rate=None, rate2=None, mx=None, basis='', volumetric=None,
        releaser='', role='', recall='', note='', periods=None, count=1, key=None):
    n = days_in(start, end) if start else ''
    cur = rate
    if start and rate is not None and rate2 is not None and not winter(start): cur = rate2
    day = volumetric if volumetric is not None else cur * per_day(start, end) if cur is not None else None
    value = None
    if day is not None and volumetric is None and status != 'Amended':      # reservation charges over the whole term, season by season
        value, d = 0, start
        while d <= end:
            q = next((q for a, b, q in periods if a <= d <= b), 0) if periods else qty
            value += q * (rate if rate2 is None or winter(d) else rate2) / dim(d); d += timedelta(1)
    key = key or (pipe, type_, k, posted, status)
    old = deals.get(key)
    deals[key] = dict(id='-'.join(str(x) for x in key[:4]) + ('-' + status if status != 'New' else '') + (f'-{start}-{"+".join(dlv)}-{rate}' if type_ == 'Retail choice' else ''),
        pipe=pipe, type=type_, posted=posted, first_seen=old['first_seen'] if old else seen, company=(f'{count} retail supplier' + 's' * (count > 1)) if type_ == 'Retail choice' else company(ship),
        shipper=ship, contract=k, status=status, start=start or '', end=end or '', days=n,
        length='' if n == '' else 'Daily' if n <= 7 else 'Month' if n <= 31 else 'Term', qty=qty if qty is not None else '',
        receipt_ids='+'.join(rec), receipts=nm(pipe, rec), receipt_area=area(pipe, rec), delivery_ids='+'.join(dlv), deliveries=nm(pipe, dlv), delivery_area=area(pipe, dlv),
        rate_month='' if cur is None else round(cur, 4), rate_day='' if day is None else round(day, 4),
        basis=basis, max_month='' if mx is None else round(mx, 4), total_usd='' if value is None else round(value),
        released_by=company(releaser) if releaser else '', role=role, recallable=recall, note=note)

def rex_firm(seen, l):
    kk, ship, b, e, q, neg, st, rows = l.split('|'); k, post = kk.split('/', 1)
    R = [x.split(',') for x in rows.split(';')]; tot = sum(int(x[4]) for x in R)
    rate = sum(float(x[3]) * int(x[4]) for x in R) / tot; mx = max(float(x[2]) for x in R)
    basis = 'Negotiated' if neg == 'Y' else 'Max rate' if abs(rate - mx) < .005 else 'Discounted'
    amended = st != 'NEW'
    put(seen, 'REX', 'Firm', k, d10(post), 'Amended' if amended else 'New', ship, d10(b), d10(e), int(q), list(dict.fromkeys(x[0] for x in R)), list(dict.fromkeys(x[1] for x in R)),
        rate, mx=mx, basis=basis, note='Existing contract amended; dates are for the whole contract' if amended else '')

ROLE = {'AMA': 'Asset manager', 'RCP': 'Retail choice', 'OTH': 'Release'}
def rex_rel(seen, l):
    f = l.split('|')
    if f[0] == 'RCP':
        _, n, q, p, b, e, r, path, st = f; m = re.match(r'S(\w+)>(\w+):([\d.]+):([\d.]+)$', path)
        put(seen, 'REX', 'Retail choice', 'various', d6(p), 'New' if st == 'N' else 'Corrected', 'RETAIL SUPPLIERS', d6(b), d6(e), int(q), [m[1]], [m[2]], float(m[3]), mx=float(m[4]),
            basis='Set by program', releaser=r, role='Retail choice', recall='Y', count=int(n), key=('REX', 'Retail choice', 'various', d6(p), st, r, b, e, path))
        return
    k, st, p, b, e, h, r, q, role, rc, perm, path = f
    R = [x.split(':') for x in path.split(';') if x[0] == 'S']; tot = sum(int(x[1]) for x in R) or 1
    rate = sum(float(x[2]) * int(x[1]) for x in R) / tot; mx = max(float(x[3]) for x in R); P = [x[0][1:].split('>') for x in R]
    extra = [x.split(':')[2] for x in path.split(';') if x[0] == 'L']
    note = (['Permanent release'] if perm == '1' else []) + ([f'Plus a ${float(extra[0]):.2f}/Dth-month lateral charge'] if extra else [])
    put(seen, 'REX', 'Asset manager' if role == 'AMA' else 'Release', k, d6(p), 'New' if st == 'N' else 'Corrected', h, d6(b), d6(e), int(q), list(dict.fromkeys(x[0] for x in P)), list(dict.fromkeys(x[1] for x in P)),
        rate, mx=mx, basis=rel_basis(rate, mx, role), releaser=r, role=ROLE.get(role, role), recall='N' if rc == 'NO' else 'Y', note='; '.join(note))
def rel_basis(rate, mx, role):
    return ('No charge (asset manager)' if role == 'AMA' else 'No charge') if rate == 0 else 'Above max' if rate > mx + .005 else 'Max rate' if abs(rate - mx) < .005 else 'Below max'

def ngpl_firm(seen, l):
    f = l.split('|'); k = re.match(r'[\d-]+', f[0])[0]
    if f[1] == '?':
        known = k in unreadable
        put(seen, 'NGPL', 'Firm', k, date(2026, 10, 31) if known else seen, 'New', AMEREN if known else 'NOT SHOWN', None, None, None, [], [], note="NGPL's site would not open this posting"); return
    per = []
    for p in f[6].split(';'):
        dt, q, path = p.split(':'); a, b = dt.split('-'); r, d = path.split('>'); per.append((d6(a), d6(b), int(q), r.split('+') if r else [], d.split('+') if d else []))
    first = next((p for p in per if p[2]), per[0]); rt = rates.get(k)
    steps = len({p[2] for p in per}) > 1; post = d6(f[1]); kw = {}
    if rt:
        unit, w, s, *deal = rt; w, s = float(w), float(s)
        if unit == 'V': kw = dict(volumetric=w if winter(d6(f[2])) else s, basis='Max rate, paid on gas moved', mx=None)
        else:
            kw = dict(rate=w, rate2=s, basis='Max rate', mx=w if winter(d6(f[2])) else s)
            if deal:
                v = deal[1].split()[0].split('/'); kw.update(rate=float(v[0]), rate2=float(v[-1]), basis={'D': 'Discounted', 'N': 'Negotiated'}[deal[0]])
    note = (['Volume steps: ' + '; '.join(f'{a:%-m/%-d/%y} {q:,}' for a, b, q, *_ in per)] if steps else []) + (['Has extension right'] if 'E' in f[7] else []) + (['Affiliate'] if 'A' in f[7] else [])
    put(seen, 'NGPL', 'Firm', k, post, 'Amended' if f[0][-1] == 'A' else 'New', f[5].replace('+', '&'), d6(f[2]), d6(f[3]), first[2], first[3], first[4],
        periods=[p[:3] for p in per], note='; '.join(note), **kw)

def ngpl_rel(seen, l):
    f = l.split('|')
    def season(s): return {x[0]: float(x[1:]) for x in s.split('/') if x}
    def go(k, type_, post, st, ship, b, e, q, role, rc, rt, mx, path, releaser, sched, count=1, key=None):
        r, d = path.split('>'); R, M = season(rt), season(mx); w = winter(d6(b)); a = R.get('p', R.get('o')); o = R.get('o', R.get('p')); m = M.get('p' if w else 'o', next(iter(M.values()), None))
        store = sched in ('NSS', 'DSS')
        put(seen, 'NGPL', type_, k, d6(post), 'New' if st == 'N' else 'Amended', ship, d6(b), d6(e), int(q), r.split('+') if r else [], d.split('+') if d else [], a, o, m,
            'Set by program' if role == 'RCP' else rel_basis(a, m, role), releaser=releaser, role=ROLE.get(role, role), recall=rc, note='Storage service' if store else '', count=count, key=key)
    if f[0] == 'RCP':
        _, n, q, p, b, e, r, rt, mx, path, sched = f
        go('various', 'Retail choice', p, 'N', 'RETAIL SUPPLIERS', b, e, q, 'RCP', 'Y', rt, mx, path, r, sched, int(n), ('NGPL', 'Retail choice', 'various', d6(p), 'N', r, b, e, path, rt))
    else:
        k, sched, st, p, b, e, h, r, q, role, rc, rt, mx, path = f
        go(k, 'Asset manager' if role == 'AMA' else 'Release', p, st, h.replace('+', '&'), b, e, q, role, rc, rt, mx, path, r.replace('+', '&'), sched)

for _, p, l in feed:
    if p == 'NP': k, *rest = l.split(' ', 5)[:6]; rates[k] = rest
RUN = {'RF': rex_firm, 'RR': rex_rel, 'NF': ngpl_firm, 'NR': ngpl_rel}
for seen, p, l in feed:
    if p in RUN: RUN[p](seen, l)
rows = sorted(deals.values(), key=lambda r: (-r['posted'].toordinal(), r['pipe'], r['type'], -(r['qty'] or 0)))
assert len({r['id'] for r in rows}) == len(rows)
def w(n, R):
    with open(OUT / n, 'w', newline='') as f:
        x = csv.DictWriter(f, R[0].keys(), lineterminator='\n'); x.writeheader(); x.writerows(R)
w('deals.csv', rows); w('checks.csv', checks)
if __name__ == '__main__':
    last = checks[-1]['date']; new = [r for r in rows if r['first_seen'] == last]
    print(len(rows), 'deals,', len(new), 'first seen on', last)
