#!/usr/bin/env python3
"""Build the REX and NGPL contract drop-off tables from contracts/raw.

Includes firm deals added by daily checks in raw/daily.
Output (contracts/data): contracts.csv, dropoffs.csv, rex_rates.csv, summary.json
Run: python3 contracts/build.py [YYYY-MM-DD]   (as-of date, default = pull date)
"""
import csv, json, re, sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / 'raw', HERE / 'data'
def newest(stem): return max(p.name for p in RAW.glob(stem + '_2*.txt'))
F = {n: newest(n) for n in ('rex_ioc', 'rex_ioc_points', 'rex_firm_trans', 'ngpl_ioc', 'ngpl_firm_trans')}
PULL, IOC = date.fromisoformat(F['rex_firm_trans'][-14:-4]), date.fromisoformat(F['rex_ioc'][-14:-4])
IOC_SRC = f'Index of customers {IOC:%-m/%-d/%Y}'
DAILY = sorted((RAW / 'daily').glob('2*.txt'))       # one file per daily check, see deals.py
ASOF = date.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else DAILY[-1].stem if DAILY else str(PULL))
SHORT = 25          # deals shorter than this many days are daily/weekly business
NEAR = 3            # a replacement must start within this many days of the expiry

def d6(s): return date(2000 + int(s[4:]), int(s[:2]), int(s[2:4]))
def d10(s): return date(int(s[6:]), int(s[:2]), int(s[3:5]))
def lines(n): return (RAW / n).read_text().strip('\n').split('\n')
def firm(pipe, n):
    """Baseline firm postings plus the ones the daily checks added (the checks overlap, so each posting counts once)."""
    seen = {}
    for l in lines(n) + [l[3:] for f in DAILY for l in f.read_text().strip().split('\n') if l.startswith(pipe + '|')]:
        seen.setdefault(l.split('|', 1)[0] + '|' + l.split('|')[1], l)
    return list(seen.values())

ALIAS = {
 'MIECO LLC': 'MIECO', 'MIECO, INC.': 'MIECO',
 'KM GAS MARKETING LLC.': 'KM GAS MARKETING', 'KM GAS MARKETING LLC': 'KM GAS MARKETING',
 'HARTREE PARTNERS, LP.': 'HARTREE PARTNERS', 'HARTREE PARTNERS, LP': 'HARTREE PARTNERS',
 'CITIGROUP ENERGY, INC.': 'CITIGROUP ENERGY', 'CITIGROUP ENERGY INC.': 'CITIGROUP ENERGY',
 'SEQUENT ENERGY MANAGEMENT, LLC': 'SEQUENT ENERGY MANAGEMENT',
 'SEQUENT ENERGY MANAGEMENT LLC': 'SEQUENT ENERGY MANAGEMENT',
}
def key(n):
    return ALIAS.get(n, n)

SHORT_NAME = {
 'CASTLETON COMMODITIES MERCHANT TRADING L.P.': 'Castleton Commodities', 'MORGAN STANLEY CAPITAL GROUP INC.': 'Morgan Stanley',
 'SHELL ENERGY NORTH AMERICA (US), L.P.': 'Shell Energy', 'UNION ELECTRIC COMPANY, D/B/A/ AMEREN MISSOURI': 'Ameren Missouri',
 'INDIANA GAS COMPANY, INC DBA CENTERPOINT ENERGY INDIANA NORTH': 'CenterPoint Indiana North',
 'CENTERPOINT ENERGY RES. CORP., D/B/A CENTERPOINT ENERGY MINN': 'CenterPoint Minnesota',
 'CENTERPOINT ENERGY RESOURCES CORP.': 'CenterPoint Energy Resources', 'JPMORGAN CHASE BANK, N.A.': 'JPMorgan Chase',
 'GREEN PLAINS TRADE GROUP LLC (DBA GREEN PLAINS ENERGY SVCS)': 'Green Plains', 'LNG INDY, LLC d/b/a KINETREX ENERGY': 'Kinetrex Energy',
 'JANE STREET ENERGY MARKETING, LLC ("JSEM")': 'Jane Street', 'J. ARON & COMPANY LLC': 'J. Aron', 'GLENCORE ENERGY USA LLC': 'Glencore Energy USA', 'PROMAN USA MARKETING LLC': 'Proman USA Marketing',
 'EIF KC LANDFILL GAS, LLC': 'EIF KC Landfill Gas', 'J.P. MORGAN VENTURES ENERGY CORPORATION': 'JP Morgan Ventures',
 'GLENCORE, LTD.': 'Glencore Ltd.', 'CONOCOPHILLIPS COMPANY': 'ConocoPhillips',
 'KANSAS GAS SERVICE, A DIVISION OF ONE GAS, INC.': 'Kansas Gas Service', 'TOTALENERGIES GAS & POWER NORTH AMERICA, INC.': 'TotalEnergies',
 'OKLAHOMA NATURAL GAS COMPANY, A DIVISION OF ONE GAS, INC.': 'Oklahoma Natural Gas', 'NEXTERA ENERGY MARKETING, LLC': 'NextEra Energy Marketing',
 'NEXTERA ENERGY SERVICES GAS, LLC': 'NextEra Energy Services Gas', 'MIDAMERICAN ENERGY COMPANY': 'MidAmerican Energy',
 'SOUTHSTAR ENERGY SERVICES LLC': 'SouthStar Energy', 'CARBONBETTER, LLC': 'CarbonBetter', 'WOODRIVER ENERGY LLC': 'WoodRiver Energy',
 'LIBERTY UTILITIES (MIDSTATES NATURAL GAS) CORP.': 'Liberty Utilities (Midstates)', "LAND'S END ENERGY, LLC": "Land's End Energy",
}
UP = set('3M BP ARC ARM CIMA DCP DRW DTE DXT EDF EJ EOG EQT ETC HRR II INR KM LNG MIECO NRG POET TC WSGP WTG US J. L-H CHP JM E'.split())
def company(n):
    """Short readable name; the same company gets one name on both pipelines."""
    if n in SHORT_NAME: return SHORT_NAME[n]
    n = ALIAS.get(n, n)
    n = re.sub(r'[,\s]+(L\.?L\.?C\.?|INC\.?|L\.?P\.?|LTD\.?|CORP\.?|CORPORATION|COMPANY|INCORPORATED)+$', '', n)
    n = re.sub(r'[,\s]+(COMPANY)$', '', n)
    small = {'OF', 'AND', 'THE'}
    out = [w if w in UP else w.lower() if w in small and i else '-'.join(p.capitalize() for p in w.split('-')) for i, w in enumerate(n.split())]
    return ' '.join(out).replace('U.s.', 'U.S.')

# ---- points ---------------------------------------------------------------
Z = {'01': 'Permian', '02': 'Midcontinent', '03': 'TexOk', '04': 'South Texas', '05': 'Louisiana',
     '06': 'Market Delivery', '07': 'Amarillo Mainline', '08': 'Gulf Coast Mainline', '09': 'Iowa-Illinois'}
PT = {'REX': {}, 'NGPL': {}}
for r in csv.DictReader(open(HERE.parent / 'ngpl/data/ngpl_points.csv')):
    PT['NGPL'].setdefault(r['loc'], (r['name'], Z[r['zone_code']]))
for l in lines('ngpl_points_extra.txt'):
    k, v = l.split('=', 1); n, z = v.split('|'); PT['NGPL'].setdefault(k, (n, Z[z]))
for l in lines('rex_points.txt'):
    k, v = l.split('=', 1); PT['REX'][k] = tuple(v.split('|'))

def pts(pipe, s, default=None):
    """'loc:qty+loc:qty' or 'loc' -> [(loc, qty or None)]"""
    out = []
    for x in filter(None, s.split('+')):
        k, _, q = x.partition(':'); out.append((k, int(q) if q else default))
    for k, _ in out: assert k in PT[pipe], (pipe, k)
    return out

# ---- index of customers ---------------------------------------------------
book = []
def add(**k):
    k.setdefault('periods', []); k.setdefault('flags', ''); k.setdefault('note', ''); k.setdefault('rate', None)
    k['shipper_key'] = key(k['shipper']); book.append(k); return k

P = {}
for l in lines(F['rex_ioc_points']):
    c, *ps = l.split()
    P[c] = {t: [(p[1:].split(':')[0], int(p.split(':')[1])) for p in ps if p[0] == t] for t in 'RD'}
for l in lines(F['rex_ioc']):
    if l[0] == '=':
        ship, _, aff = l[1:].partition('~'); continue
    c, s, b, e, days, neg, q = l.split()
    k = add(pipe='REX', contract=c, shipper=ship, sched={'F': 'FTS', 'H': 'C-HUB-FS'}[s], start=d6(b), end=d6(e),
            neg=neg, qty=int(q), rec=P[c]['R'], dlv=P[c]['D'], src=IOC_SRC, posted=None,
            storage=False, evergreen=None, affil=aff or 'N')
    if k['end'] < IOC:
        k['evergreen'] = IOC + timedelta(days=int(days))
        k['note'] = f"Primary term ended {k['end']:%-m/%-d/%Y}; still in service, earliest exit about {k['evergreen']:%-m/%-d/%Y}"
    if k['qty'] == 0: k['note'] = 'Seasonal quantity: REX posts the amount in effect on 10/1, which was zero'
TY = {'F': 'FTS', 'G': 'FTSG', 'D': 'DSS', 'N': 'NSS', 'X': 'FFTS'}
for l in lines(F['ngpl_ioc']):
    if l[0] == '=':
        ship = l[1:]; continue
    f = [x for x in l.split(' ') if x and x[0] != '#']
    t = TY[f[0][-1]]; r = d = ''
    if len(f) > 5: r, d = f[5].split('>')
    k = add(pipe='NGPL', contract=f[0][:-1], shipper=ship, sched=t, start=d6(f[1]), end=d6(f[2]), neg=f[4],
            qty=int(f[3]), rec=pts('NGPL', r, int(f[3])), dlv=pts('NGPL', d, int(f[3])),
            src=IOC_SRC, posted=None, storage=t in ('NSS', 'DSS'), evergreen=None, affil='N')
    if k['qty'] == 0: k['note'] = 'Zero quantity posted on 10/1'
BY = {(k['pipe'], k['contract']): k for k in book}
n_ioc = Counter(k['pipe'] for k in book)

# ---- firm transactional reports -------------------------------------------
rates, changes = [], {}
for l in firm('RF', F['rex_firm_trans']):
    kk, ship, b, e, q, neg, st, rows = l.split('|')
    c, post = kk.split('/', 1); rw = [x.split(',') for x in rows.split(';')]
    R, D = defaultdict(int), defaultdict(int)
    for r, d, mx, ch, qq in rw: R[r] += int(qq); D[d] += int(qq)
    rate = sum(float(x[3]) * int(x[4]) for x in rw) / sum(int(x[4]) for x in rw)
    for r, d, mx, ch, qq in rw:
        assert r in PT['REX'] and d in PT['REX'], (r, d)
        rates.append(dict(contract=c, posted=d10(post), company=company(ship), shipper=ship, start=d10(b), end=d10(e), receipt=r,
             receipt_name=PT['REX'][r][0], delivery=d, delivery_name=PT['REX'][d][0], qty_dth_d=int(qq),
             rate_usd_dth_month=float(ch), max_rate_usd_dth_month=float(mx), negotiated=neg, status=st,
             days=(d10(e) - d10(b)).days + 1))
    if st == 'AMENDED':
        o = BY['REX', c]; changes['REX', c] = (o['end'], d10(e), d10(post), o['qty'], int(q))
        o.update(end=d10(e), qty=int(q), rate=rate, posted=d10(post), src=f'Amended {post}')
        o['note'] = f"Extended from {changes['REX', c][0]:%-m/%-d/%Y} by amendment posted {d10(post):%-m/%-d/%Y}"
        continue
    BY['REX', c] = add(pipe='REX', contract=c, shipper=ship, sched='FTS', start=d10(b), end=d10(e), neg=neg, qty=int(q),
        rec=sorted(R.items()), dlv=sorted(D.items()), src=f'Firm transaction posted {post}', posted=d10(post),
        storage=False, evergreen=None, affil='N', rate=rate)

unreadable = []
T = defaultdict(list)
for l in firm('NF', F['ngpl_firm_trans']):
    f = l.split('|')
    if f[1] == '?': unreadable.append(f[0][:-1]); continue
    T[f[0][:-2]].append((d6(f[1]), f[0][-1], f))
for c, L in T.items():
    L.sort(key=lambda x: (x[0], x[1] == 'A'))          # latest posting wins; an amendment outranks New on one day
    post, st, f = L[-1]
    per = []
    for p in f[6].split(';'):
        dt, q, path = p.split(':'); b, e = dt.split('-'); r, d = path.split('>')
        per.append((d6(b), d6(e), int(q), pts('NGPL', r), pts('NGPL', d)))
    last = [p for p in per if p[2]][-1]
    BY['NGPL', c] = add(pipe='NGPL', contract=c, shipper=f[5].replace('+', '&'), sched=TY[f[0][-2]], start=d6(f[2]), end=d6(f[3]),
        neg=f[4], qty=last[2], rec=last[3], dlv=last[4], src=f'Firm transaction posted {post:%m/%d/%Y}', posted=min(x[0] for x in L),
        storage=False, evergreen=None, affil='Y' if 'A' in f[7] else 'N',
        periods=[(a, b, q) for a, b, q, *_ in per] if len(per) > 1 and len({p[2] for p in per}) > 1 else [],
        flags='Has extension right' if 'E' in f[7] else '')
if unreadable: print('NGPL would not open these postings, handle by hand:', unreadable)

# ---- drop-off events ------------------------------------------------------
def days(k): return (k['end'] - k['start']).days + 1
def locs(k): return {x for x, _ in k['rec']}, {x for x, _ in k['dlv']}
def same_path(a, b):
    (ar, ad), (br, bd) = locs(a), locs(b)
    return bool(ar & br) and bool(ad & bd)

ev = [dict(k=k, end=k['end'], qty=k['qty'], kept=0, taken=[], kept_by=[]) for k in book if k['end'] >= IOC]
for (pipe, c), (old, new, post, oq, nq) in changes.items():
    k = BY[pipe, c]
    ev.append(dict(k=dict(k, end=old, qty=oq), end=old, qty=oq, kept=min(oq, nq), taken=[], ext=new, kept_by=[(k, min(oq, nq))]))

pool = {id(k): k['qty'] for k in book if k['posted'] and days(k) >= SHORT and k['src'][0] == 'F'}
news = [k for k in book if id(k) in pool]
todo = sorted((e for e in ev if days(e['k']) >= SHORT and not e['k']['storage'] and 'ext' not in e), key=lambda e: (e['end'], -e['qty']))
def near(e, n): return n is not e['k'] and n['pipe'] == e['k']['pipe'] and -NEAR <= (n['start'] - e['end']).days <= NEAR
for own in (True, False):                                # same shipper gets first claim on a new deal's quantity
    for e in todo:
        for n in news:
            need = e['qty'] - e['kept'] - sum(q for _, q in e['taken'])
            if need <= 0: break
            if pool[id(n)] and near(e, n) and same_path(e['k'], n) and (n['shipper_key'] == e['k']['shipper_key']) == own:
                q = min(need, pool[id(n)]); pool[id(n)] -= q
                if own: e['kept'] += q; e['kept_by'].append((n, q))
                else: e['taken'].append((n, q))

AMEREN = 'UNION ELECTRIC COMPANY, D/B/A/ AMEREN MISSOURI'
def status(e):
    k = e['k']; t = sum(q for _, q in e['taken']); past = e['end'] < ASOF
    if 'ext' in e: return 'Extended'
    if k['storage']: return 'Storage contract' 
    if days(k) < SHORT: return 'Short-term deal'
    if k['qty'] == 0: return 'Zero quantity'
    if k['pipe'] == 'NGPL' and k['shipper'] == AMEREN and e['end'] == date(2026, 10, 31): return 'Unclear'
    if not past: return 'Coming up'
    if e['kept'] >= e['qty']: return 'Renewed'
    if e['kept'] + t >= e['qty']: return 'Renewed in part' if e['kept'] else 'Path sold to others'
    if e['kept'] + t: return 'Partly replaced'
    return 'No match posted'

def nm(pipe, L): return ' + '.join(PT[pipe][x][0] for x, _ in L)
def grp(pipe, L):
    c = Counter()
    for x, q in L: c[PT[pipe][x][1]] += (q or 0) + 1
    return c.most_common(1)[0][0] if c else ''
def ids(L): return '+'.join(x for x, _ in L)
def who(L): return '; '.join(f"{company(n['shipper'])} {q:,} (K {n['contract']}, to {n['end']:%-m/%-d/%Y})" for n, q in L)

rows = []
for e in ev:
    k = e['k']; t = sum(q for _, q in e['taken']); s = status(e)
    m = s in ('Renewed', 'Renewed in part', 'Path sold to others', 'Partly replaced', 'No match posted', 'Extended')
    rows.append(dict(pipe=k['pipe'], drop_date=e['end'], company=company(k['shipper']), shipper=k['shipper'], contract=k['contract'], rate_schedule=k['sched'],
        qty=e['qty'], unit='Dth stored' if k['sched'] == 'NSS' else 'Dth/d', start=k['start'], term_days=days(k), negotiated=k['neg'],
        receipt_ids=ids(k['rec']), receipts=nm(k['pipe'], k['rec']), receipt_area=grp(k['pipe'], k['rec']),
        delivery_ids=ids(k['dlv']), deliveries=nm(k['pipe'], k['dlv']), delivery_area=grp(k['pipe'], k['dlv']),
        status=s, kept_by_shipper=e['kept'] if m else '', to_other_shippers=t if m else '',
        unreplaced=max(0, e['qty'] - e['kept'] - t) if m else '', replacement=who(e['kept_by'] + e['taken']) if m else '',
        rex_rate_usd_dth_month=round(k['rate'], 4) if k['rate'] and 'ext' not in e else '',
        schedule='; '.join(f"{a:%-m/%-d/%y}-{b:%-m/%-d/%y}: {q:,}" for a, b, q in k['periods']),
        note='; '.join(x for x in (k['flags'], k['note'] if 'ext' not in e else '') if x), source=k['src'] if 'ext' not in e else IOC_SRC))
rows.sort(key=lambda r: (r['drop_date'], r['pipe'], -r['qty']))
OUT.mkdir(exist_ok=True)
def w(n, R):
    with open(OUT / n, 'w', newline='') as f:
        x = csv.DictWriter(f, R[0].keys(), lineterminator='\n'); x.writeheader(); x.writerows(R)
for n, r in enumerate(rates): r['line'] = f"{r['contract']}-{n + 1}"   # unique row name
w('dropoffs.csv', rows); w('rex_rates.csv', sorted(rates, key=lambda r: (r['posted'], r['contract'])))
w('contracts.csv', [dict(pipe=k['pipe'], contract=k['contract'], shipper=k['shipper'], rate_schedule=k['sched'], start=k['start'], end=k['end'],
    qty=k['qty'], negotiated=k['neg'], affiliate=k['affil'], receipt_ids=ids(k['rec']), delivery_ids=ids(k['dlv']),
    active_on_asof='Y' if k['start'] <= ASOF and (k['end'] >= ASOF or k['evergreen']) else 'N', source=k['src'], note=k['note'])
    for k in sorted(book, key=lambda k: (k['pipe'], k['end'], k['contract']))])
s = {'asof': str(ASOF), 'pulled': str(PULL), 'index_date': str(IOC), 'index_contracts': dict(n_ioc), 'unreadable': unreadable}
(OUT / 'summary.json').write_text(json.dumps(s, indent=1) + '\n')
w('pull.csv', [dict(asof=ASOF, index_date=IOC, rex_contracts=n_ioc['REX'], ngpl_contracts=n_ioc['NGPL'])])
print(s, len(book), 'contracts', len(rows), 'events')
