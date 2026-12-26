"""Collect public schedules into the existing GitHub archives, then build Muse feeds."""
import csv
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

import audit_balances as audit

CT = ZoneInfo('America/Chicago')
CYC = audit.CYCLES
REX = Path('rex/data')
NG = Path('ngpl/data/raw')
POSTS = Path('postings.json')


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def save(path, value):
    path.write_text(json.dumps(value, separators=(',', ':'))+'\n')


def number(value):
    v = value.replace(',', '').strip()
    check(v.isdigit(), f'Expected nonnegative quantity, got {value!r}')
    return int(v)


def date(s):
    return dt.datetime.strptime(s, '%m/%d/%Y').date()


def unique(pairs):
    result = {}
    for k, v in pairs:
        check(k not in result, f'Duplicate {k}')
        result[k] = v
    return result


def rex(data, day, n, p, meta):
    d = f'{day.month}/{day.day}/{day.year}'
    code = [1,2,3,4,6][n-1]
    key = f'{d}~{code}'
    times = {}
    points = meta['points']
    qty, caps = {}, {}
    for side, label in zip('RDEW', ['Receipt','Delivery','Eastbound','Westbound']):
        block = data[side]
        fields = dict(block['fields'])
        check(date(fields['mainContent_tbGasFlow']) == day and
              fields['mainContent_ddlCycle'] == str(code) and
              'mainContent_rb'+label in fields, 'Wrong Tallgrass selection')
        match = re.search(r'Cycle: (.*?) Post Date: (\S+) Post Time: ([0-9:]+)',block['meta'])
        check(match and match[1].replace('Intra-Day ','ID') == CYC[n-1], 'Unposted or wrong Tallgrass cycle')
        times[side] = match[2]+' '+match[3]
        rows = unique((r[1],r) for r in block['rows'] if len(r)>9 and r[0]=='Detail')
        if side in 'EW':
            order = [s[0] for s in meta['segIds'][side]]
            check(set(rows)==set(order),'REX segment roster changed')
            meta['S'][key+'~'+side] = ','.join(str(number(rows[i][7])) for i in order)
            cap = ','.join(str(number(rows[i][6])) for i in order)
            if n >= max([i+1 for i,c in enumerate('12346') if d+'~'+c in p] or [0]):
                meta['SC'][d+'~'+side] = cap
            continue
        idx = {r[0]:i for i,r in enumerate(points) if r[2]==side}
        check(idx.keys()<=rows.keys() and len(rows)>=60, 'Incomplete REX roster')
        for loc, r in rows.items():
            q, cap = number(r[9]), number(r[8])
            if loc not in idx:
                if not q:
                    continue
                idx[loc] = len(points)
                points.append([loc,r[2],side,r[3],r[4],number(r[6])])
            i = idx[loc]
            check(points[i][4]==r[4], 'REX segment changed '+loc)
            if q:
                qty[i]=q
            if cap:
                caps[i]=cap
        check(any(number(r[9]) for r in rows.values()),'Empty REX direction')
    def compact(values):
        return ','.join(f'{i}:{v}' for i,v in sorted(values.items()))
    if n >= max([i+1 for i,c in enumerate('12346') if d+'~'+c in p] or [0]):
        meta['lastCap'][d] = compact(caps)
    p[key] = compact(qty)
    return times


def ngpl(data, day, n):
    known = {}
    for path in [NG/'points.psv',NG/'points_extra.psv']:
        for line in path.read_text().splitlines():
            r = line.split('|')
            known[r[0]+r[4]]=r
    snap = dict(new=[],qty={},caps={})
    times = {}
    for side, label in zip('RDST',['Receipt Location','Delivery Location','Pipeline segment','Storage Area']):
        header = data[side][1]
        check(header[0]=='6931794' and date(header[2].split()[0])==day and
              header[3].upper().replace('INTRADAY ','ID')==CYC[n-1].upper() and
              header[4].startswith(label), 'Wrong NGPL day, cycle or direction')
        times[side]=header[6]
        rows = [r for r in data[side][3:] if r and r[0] and r[0].isdigit()]
        if side=='T':
            st = unique((r[8],r) for r in rows if r[0]=='47422')
            snap['storage']=[number(st[k][i]) for i in (5,4) for k in ('SI','SW')]
        elif side=='S':
            def norm(a,b,c):
                return a,' '.join(b.split()),c
            segs=unique((norm(r[0],r[1],r[8]),[number(r[4]),number(r[5])]) for r in rows)
            order=[norm(*line.split('|')[:3]) for line in (NG/'segments.psv').read_text().splitlines()]
            check(set(segs)==set(order),'NGPL segment roster changed')
            snap['segments']=[segs[k] for k in order]
        else:
            pts=unique((r[0]+side,r) for r in rows)
            check(len(pts)>=(230 if side=='R' else 440) and
                  all(k in pts for k in known if k.endswith(side)), 'Incomplete NGPL roster')
            check(any(number(r[6]) for r in rows),'Empty NGPL direction')
            for k,r in pts.items():
                q, cap = number(r[6]), number(r[5])
                if k in known:
                    check(known[k][2:4]==r[2:4],'NGPL zone or segment changed '+k)
                elif q:
                    check(r[2] in [f'{j:02}' for j in range(1,10)],'Unknown zone')
                    snap['new'].append([r[0],r[1].strip(),r[2],r[3],side,str(number(r[4])),str(cap),r[9]])
                if q:
                    snap['qty'][k]=q
                if q or k in known:
                    snap['caps'][k]=cap
    return snap,times


def ingest(folder):
    import copy
    p,meta,live,posts=map(load,[REX/'p.json',REX/'meta.json',NG/'live.json',POSTS])
    errors=[]
    for path in sorted(folder.glob('*.json')):
        pipe, rest=path.stem.split('-',1)
        iso, c=rest.rsplit('-',1)
        day,n=dt.date.fromisoformat(iso),int(c)
        data=load(path)
        try:
            if pipe=='rex':
                newp,newmeta=p.copy(),copy.deepcopy(meta)
                times=rex(data,day,n,newp,newmeta)
                p,meta=newp,newmeta
            else:
                check(pipe=='ngpl' and ((iso,c)>('2026-12-07','1') or (iso,c)==('2026-12-06','5')),'Protected legacy export')
                snap,times=ngpl(data,day,n)
                live[iso+'~'+c]=snap
            posts[path.stem]=dict(posted_ct=times,captured_utc=data['captured'])
        except Exception as e:
            errors.append(f'{path.stem}: {e}')
    for path,obj in [(REX/'p.json',p),(REX/'meta.json',meta),(NG/'live.json',live),(POSTS,posts)]:
        save(path,obj)
    return errors


DUE_MINUTES = {'rex': [-405, -165, 800, 1080, 1335], 'ngpl': [-420, -180, 780, 1050, 1320]}


def cycle_due(pipe, iso, n):
    day = dt.date.fromisoformat(iso)
    return dt.datetime.combine(day, dt.time(), CT) + dt.timedelta(minutes=DUE_MINUTES[pipe][n - 1])


def plan(now):
    # Minutes after midnight CT relative to gas day. Allow for posting delays.
    jobs = {}
    for pipe, minutes in DUE_MINUTES.items():
        known = set(audit.daily(pipe))
        due = []
        for offset in range(-13, 2):
            day = now.date() + dt.timedelta(days=offset)
            for i, m in enumerate(minutes):
                start = dt.datetime.combine(day, dt.time(), CT) + dt.timedelta(minutes=m)
                if start <= now and (str(day), CYC[i]) not in known and day >= dt.date(2026, 12, 6):
                    due.append((start, str(day), i + 1))
        due.sort(reverse=True)
        jobs[pipe] = [(d, n) for _, d, n in due[:8]]
    return jobs


def publish():
    with tempfile.TemporaryDirectory() as tmp:
        audit.verify_builds(Path(tmp),publish=True)
    audit.main()
    with open('ngpl/data/ngpl_point_sched.csv',newline='') as f:
        reader=csv.DictReader(f)
        rows=[r for r in reader if r['point_key']=='3592-D']
        check(len(rows)>=35,'Missing Henry Hub extract')
        with open('raw/ngpl.csv','w',newline='') as out:
            writer=csv.DictWriter(out,fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    subprocess.run([sys.executable,'build.py'],check=True)


def run():
    now=dt.datetime.now(CT)
    jobs=plan(now)
    print('Pending cycles',jobs,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        save(folder/'plan',jobs)
        outcome=0
        if any(jobs.values()):
            outcome=subprocess.run(['node','collect.cjs',str(folder/'plan'),tmp]).returncode
        errors=ingest(folder)
    publish()
    remaining = plan(now)
    print('Still pending', remaining, errors)
    # A cycle only fails the run while it is fresh: due more than 2h ago
    # (posting-delay grace) but less than 48h ago. Older holes keep being
    # retried by plan() and are reported as warnings, but must not fail
    # every run forever (e.g. REX 2026-12-18/21 ID1, which the collector
    # cannot retrieve) — that turned the failure email into noise while
    # publishing kept succeeding.
    def fresh(pipe, iso, n):
        age = now - cycle_due(pipe, iso, n)
        return dt.timedelta(hours=2) <= age <= dt.timedelta(hours=48)
    fresh_pending = [(pipe, iso, n) for pipe, jobs_ in remaining.items()
                     for iso, n in jobs_ if fresh(pipe, iso, n)]
    stale_pending = [(pipe, iso, n) for pipe, jobs_ in remaining.items()
                     for iso, n in jobs_ if not fresh(pipe, iso, n)
                     and now - cycle_due(pipe, iso, n) > dt.timedelta(hours=48)]
    fresh_errors = []
    for error in errors:
        stem = error.split(':', 1)[0]
        pipe, rest = stem.split('-', 1)
        iso, c = rest.rsplit('-', 1)
        if fresh(pipe, iso, int(c)):
            fresh_errors.append(error)
    for pipe, iso, n in stale_pending:
        print(f'::warning::Stale missing cycle {pipe} {iso} {CYC[n - 1]} '
              '(still retried, not failing the run)')
    import os
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as report:
            for pipe in jobs:
                print(pipe.upper(), "pending in next batch", remaining[pipe], file=report)
            if stale_pending:
                print("Stale holes (retried, not failing):", stale_pending, file=report)
            for row in list(audit.read("interconnects.csv"))[-15:]:
                if row["status"] == "different":
                    print(row["gas_day"], row["cycle"], row["location"], row["difference_dth"], "Dth  ", file=report)
    if fresh_pending or fresh_errors:
        Path('.feeds-incomplete').touch()


if __name__=='__main__':
    run()
