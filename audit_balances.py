"""Read-only archive checks. Write matched schedules to interconnects.csv."""
import csv
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CYCLES = ['Timely', 'Evening', 'ID1', 'ID2', 'ID3']


def verify_builds(work, publish=False):
    # Recreate the staging layout expected by the original REX collector.
    rex = ROOT / 'rex'
    (work / 'out').mkdir()
    (work / 'pull').mkdir()
    for name in ('meta.json', 'p.json'):
        shutil.copy(rex / 'data' / name, work)
    for src in (rex / 'data').glob('hist_*.txt'):
        shutil.copy(src, work / 'pull')
    for name in ('build.py', 'hist.py'):
        shutil.copy(rex / 'collector' / name, work)
    shutil.copytree(ROOT / 'ngpl/data/raw', work / 'ngpl/data/raw')
    ng = work / 'ngpl/collector'
    ng.mkdir()
    shutil.copy(ROOT / 'ngpl/collector/build.py', ng)
    for pipe, folder, output in [('rex', work, work/'out'), ('ngpl', ng, ng.parent/'data')]:
        subprocess.run([sys.executable, '-I', 'build.py'], cwd=folder, check=True)
        for src in sorted(output.glob('*.csv')):
            if publish:
                shutil.copyfile(src, ROOT / pipe / 'data' / src.name)
            if src.read_bytes() != (ROOT / pipe / 'data' / src.name).read_bytes():
                raise ValueError(f'Rebuild differs for {src.name}')
            print('Verified', src.name)


def read(path):
    with (ROOT / path).open(newline='') as f:
        yield from csv.DictReader(f)


def index(rows, field):
    result = {}
    for row in rows:
        key = row['gas_day'], row['cycle'], row[field]
        if key in result:
            raise ValueError(f'Duplicate {key}')
        result[key] = row
    return result


def schedules(pipe):
    def data(name):
        return read(f'{pipe}/data/{pipe}_{name}.csv')

    points = index(data('point_sched'), 'point_key')
    pools = {r['point_key'] for r in data('points') if r.get('is_pool') == 'Y'}
    totals = defaultdict(lambda: [0, 0])
    for (day, cycle, key), row in points.items():
        if key not in pools:
            side = ['Receipt', 'Delivery'].index(row['dir'])
            totals[day, cycle, row['zone']][side] += int(row['sched_dth'])
    if pipe == 'ngpl':
        for r in data('storage'):
            totals[r['gas_day'], r['cycle'], 'Storage (system)'] = [
                int(r['withdrawal_dth']), int(r['injection_dth'])]
    zones = index(data('zone_balance'), 'zone')
    for key, row in zones.items():
        a, b = totals.pop(key, [0, 0])
        if [a, b, a-b] != [int(row[k+'_dth']) for k in ('receipts', 'deliveries', 'net')]:
            raise ValueError(f'{pipe} zone mismatch {key}')
    if totals:
        raise ValueError(f'Unreported zones {list(totals)}')
    print(pipe, len(zones), 'zone rows reconciled')
    return {k: int(v['sched_dth']) for k, v in points.items()}


def daily(pipe):
    sums=defaultdict(lambda:[0,0])
    for row in read(f'{pipe}/data/{pipe}_zone_balance.csv'):
        entry=sums[row['gas_day'],row['cycle']]
        entry[0]+=int(row['receipts_dth'])
        entry[1]+=int(row['deliveries_dth'])
    return sums


def feeds():
    posts=json.loads((ROOT/'postings.json').read_text())
    with (ROOT/'daily_cycles.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('pipeline gas_day cycle receipts_dth deliveries_dth net_dth receipts_dod_dth deliveries_dod_dth net_dod_dth prior_cycle_net_change_dth'.split())
        for pipe in ('rex','ngpl'):
            sums=daily(pipe)
            for d,c in sorted(sums,key=lambda k:(k[0],CYCLES.index(k[1]))):
                a,b=sums[d,c]
                prev=str(dt.date.fromisoformat(d)-dt.timedelta(days=1))
                prior=sums.get((prev,c))
                i=CYCLES.index(c)
                last=sums.get((d if i else prev,CYCLES[i-1]))
                diff=[a-prior[0],b-prior[1],a-b-prior[0]+prior[1]] if prior else [None]*3
                w.writerow([pipe.upper(),d,c,a,b,a-b,*diff,a-b-last[0]+last[1] if last else None])
    return posts


def main():
    with tempfile.TemporaryDirectory() as tmp:
        verify_builds(Path(tmp))
    rex, ng = schedules('rex'), schedules('ngpl')
    hh = index((r for r in read('meters.csv') if r['loc']=='44949'), 'direction')
    posts=feeds()
    rows = []
    for d, c in sorted({k[:2] for k in ng.keys() | rex.keys()}, key=lambda k: (k[0], CYCLES.index(k[1]))):
        for name, loc in [('Jefferson','42499'), ('Moultrie','44413')]:
            rows.append([d,c,name,'REX '+loc+'-D','NGPL '+loc+'-R',
                         rex.get((d,c,loc+'-D')),ng.get((d,c,loc+'-R'))])
        cycle = c.replace('ID','Intraday ')
        sides = [hh.get((d,cycle,s)) for s in 'RD']
        net = int(sides[0]['scheduled'])-int(sides[1]['scheduled']) if all(sides) else None
        rows.append([d,c,'Henry Hub','NGPL 3592-D','Sabine 44949 R minus D',
                     ng.get((d,c,'3592-D')),net])
    with (ROOT/'interconnects.csv').open('w',newline='') as f:
        writer = csv.writer(f)
        writer.writerow('gas_day cycle location upstream downstream sent_dth received_dth difference_dth status upstream_posted_ct downstream_posted_ct'.split())
        for row in rows:
            sent, received = row[-2:]
            delta = None if None in (sent,received) else sent-received
            status = 'unpaired' if delta is None else 'different' if delta else 'equal'
            d,c,name=row[:3]
            def posted(pipe,side):
                key=f'{pipe}-{d}-{CYCLES.index(c)+1}'
                return posts.get(key,{}).get('posted_ct',{}).get(side,'')
            if name=='Henry Hub':
                times=[posted('ngpl','D'),hh.get((d,c.replace('ID','Intraday '),'R'),{}).get('posted_ct','')]
            else:
                times=[posted('rex','D'),posted('ngpl','R')]
            writer.writerow(row+[delta,status,*times])


if __name__ == '__main__':
    main()
