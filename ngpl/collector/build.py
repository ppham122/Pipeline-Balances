#!/usr/bin/env python3
"""Build tidy NGPL CSVs from the compact raw pull in ../data/raw/.

raw/points.psv       loc|name|zone|seg|R/D|design|op_cap(latest)|flow_ind  (row order = point index)
raw/sched_delta.txt  gasday~cycle=idx(decimal):sched36,...  Timely lists every nonzero point; later cycles
                     list only points that changed vs the previous cycle of the same gas day.
raw/segments.psv     seg|name|TD1/TD2|design   (row order = segment row index)
raw/seg_flows.txt    gasday~cycle=op36:sched36,... one pair per segment row
raw/storage.txt      gasday~cycle=inj:wd system-wide storage scheduled quantities
raw/points_extra.psv points first seen after the original pull (same columns as points.psv)
raw/id2_points.txt   12/6 ID2 point pull: locD:sched36:op36:design36 for every nonzero point
raw/seg_id2.txt      12/6 ID2 segment pull: seg|name|TD|op|sched
raw/storage_id2.txt  12/6 ID2 storage, same form as storage.txt
raw/locations.txt, locations2.txt  EBB Location Data Download, active locations:
                     loc|dir|county36|state|type|seg|party36 with N:/C: (and N+:/C+:) dictionaries
raw/opcap_line.txt   point operating capacity where it differs from design (same in every cycle pulled)
"""
import csv, os, json, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, '..', 'data', 'raw'); OUT = os.path.join(HERE, '..', 'data')
CYC = {'1': 'Timely', '2': 'Evening', '3': 'ID1', '4': 'ID2', '5': 'ID3'}
ZONES = {'01': 'Permian', '02': 'Midcontinent', '03': 'TexOk', '04': 'South Texas', '05': 'Louisiana',
         '06': 'Market Delivery', '07': 'Amarillo Mainline', '08': 'Gulf Coast Mainline', '09': 'Iowa-Illinois'}
ZORD = ['01', '02', '07', '09', '03', '04', '05', '08', '06']   # supply south/west -> market north
SEGLINE = {**{s: 'Amarillo' for s in (3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14)},
           **{s: 'A/G Line' for s in (1, 2, 15, 16, 17)},
           **{s: 'Gulf Coast' for s in (18, 20, 21, 22, 25, 26, 27, 28)},
           **{s: 'LA Line' for s in (23, 24)}, **{s: 'Market' for s in range(29, 41)}}
b36 = lambda s: int(s, 36)

pts = [l.rstrip('\n').split('|') for l in open(os.path.join(RAW, 'points.psv'))]
pts += [l.rstrip('\n').split('|') for l in open(os.path.join(RAW, 'points_extra.psv')) if l.strip()]
PIDX = {(p[0], p[4]): i for i, p in enumerate(pts)}

# New exports store complete nonzero schedules per cycle. Keep legacy indices fixed.
live = json.load(open(os.path.join(RAW, 'live.json'))) if os.path.exists(os.path.join(RAW,'live.json')) else {}
legacy_caps = [r[6] for r in pts]
for key, snap in sorted(live.items()):
    for row in snap['new']:
        k = row[0],row[4]
        if k not in PIDX:
            PIDX[k] = len(pts)
            pts.append(row)
    for k, cap in snap['caps'].items():
        pts[PIDX[k[:-1],k[-1]]][6] = str(cap)

# ---- location attributes (EBB Location Data Download) ----
TYPES = {'LDC': 'LDC (utility)', 'INT': 'Pipeline interconnect', 'EGN': 'Power plant', 'VIR': 'Citygate / virtual (CDP)',
         'PPT': 'Pooling point', 'STR': 'Storage field', 'WHD': 'Wellhead', 'PLT': 'Processing plant', 'GTH': 'Gathering',
         'LNG': 'LNG export', 'OTH': 'Other', 'RNG': 'Renewable gas', 'END': 'End user'}
a = open(os.path.join(RAW, 'locations.txt')).read().rstrip('\n').split('\n')
b = open(os.path.join(RAW, 'locations2.txt')).read().rstrip('\n').split('\n')
PN = a[0][2:].split('~') + b[0][3:].split('~'); CN = a[1][2:].split('~') + b[1][3:].split('~')
LOC = {}
for l in a[2:] + b[2:]:
    L, dfl, c, st, ty, sg, n = l.split('|')
    party = ' '.join(PN[int(n, 36)].replace(',', ' ').split())
    LOC[L] = dict(dir_flo=dfl, county=CN[int(c, 36)].title(), state=st, loc_type=ty, type_label=TYPES.get(ty, ty), seg_ebb=sg, party=party)
with open(os.path.join(OUT, 'ngpl_locations.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['loc', 'dir_flo', 'county', 'state', 'loc_type', 'type_label', 'seg', 'counterparty'])
    for L in sorted(LOC, key=int):
        x = LOC[L]; w.writerow([L, x['dir_flo'], x['county'], x['state'], x['loc_type'], x['type_label'], x['seg_ebb'], x['party']])
with open(os.path.join(OUT, 'ngpl_points.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['point_key', 'loc', 'name', 'dir', 'zone_code', 'zone', 'seg', 'line', 'design_cap', 'op_cap_latest', 'flow_ind', 'loc_type', 'type_label', 'counterparty', 'county', 'state'])
    for loc, name, zn, seg, d, des, op, fi in pts:
        x = LOC.get(loc, {})
        w.writerow([f'{loc}-{d}', loc, name, 'Receipt' if d == 'R' else 'Delivery', zn, ZONES.get(zn, zn), seg,
                    SEGLINE.get(int(seg), ''), des, op, fi, x.get('loc_type', ''), x.get('type_label', 'Unknown'), x.get('party', ''), x.get('county', ''), x.get('state', '')])

sched = {}  # (day, cyc) -> {idx: qty}
for line in open(os.path.join(RAW, 'sched_delta.txt')):
    k, v = line.strip().split('='); day, c = k.split('~')
    cur = {} if c == '1' else dict(sched[(day, str(int(c) - 1))])
    for it in v.split(','):
        i, q = it.split(":"); cur[int(i)] = b36(q)
    sched[(day, c)] = cur
# 12/6 ID2, pulled separately: full list of nonzero points
cur = {}
for it in open(os.path.join(RAW, 'id2_points.txt')).read().strip().split(','):
    k, q, op, des = it.split(':'); cur[PIDX[(k[:-1], k[-1])]] = b36(q)
sched[('2026-12-06', '4')] = cur

stor = {}
for it in open(os.path.join(RAW, 'storage.txt')).read().strip().split(','):
    k, v = it.split('='); inj, wd = v.split(':'); stor[tuple(k.split('~'))] = (int(inj), int(wd))
for it in open(os.path.join(RAW, 'storage_id2.txt')).read().split():
    k, v = it.split('='); inj, wd = v.split(':'); stor[tuple(k.split('~'))] = (int(inj), int(wd))

for key, snap in live.items():
    k = tuple(key.split('~'))
    sched[k] = {PIDX[pt[:-1],pt[-1]]:q for pt,q in snap['qty'].items()}
    stor[k] = snap['storage'][:2]

bal = {}; tbal = {}; pbal = {}
order = sorted(sched)
with open(os.path.join(OUT, 'ngpl_point_sched.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['gas_day', 'cycle', 'point_key', 'loc', 'name', 'dir', 'zone', 'seg', 'sched_dth', 'chg_dth', 'util_pct'])
    for n_, (day, c) in enumerate(order):
        m = sched[(day, c)]
        prior = (day,str(int(c)-1)) if c != '1' else (str(dt.date.fromisoformat(day)-dt.timedelta(days=1)),'5')
        prev = sched.get(prior)
        for i in sorted(set(m) | set(prev or {})):
            q = m.get(i, 0); pq = (prev or {}).get(i, 0)
            if not q and not pq: continue
            loc, name, zn, seg, d, des, op, fi = pts[i]
            if day+'~'+c in live:
                op = live[day+'~'+c]['caps'].get(loc+d,0)
            elif i < len(legacy_caps):
                op = legacy_caps[i]
            util = round(100 * q / int(op), 1) if int(op) > 1 else ''
            w.writerow([day, CYC[c], f'{loc}-{d}', loc, name, 'Receipt' if d == 'R' else 'Delivery', ZONES.get(zn, zn), seg, q,
                        q - pq if prev is not None else '', util])
            if not q: continue
            b = bal.setdefault((day, c, zn), [0, 0]); b[0 if d == 'R' else 1] += q
            x = LOC.get(loc, {}); ty = x.get('type_label', 'Unknown')
            b = tbal.setdefault((day, c, ty), [0, 0]); b[0 if d == 'R' else 1] += q
            if x.get('loc_type') in ('INT', 'LNG', 'STR'):
                b = pbal.setdefault((day, c, x.get('party', ''), ty), [0, 0, 0]); b[0 if d == 'R' else 1] += q; b[2] += 1

with open(os.path.join(OUT, 'ngpl_type_balance.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['gas_day', 'cycle', 'point_type', 'receipts_dth', 'deliveries_dth', 'net_dth'])
    for (day, c, ty), (r, d) in sorted(tbal.items()):
        w.writerow([day, CYC[c], ty, r, d, r - d])
with open(os.path.join(OUT, 'ngpl_party_balance.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['gas_day', 'cycle', 'counterparty', 'point_type', 'points', 'receipts_dth', 'deliveries_dth', 'net_dth'])
    for (day, c, pa, ty), (r, d, n) in sorted(pbal.items()):
        w.writerow([day, CYC[c], pa, ty, n, r, d, r - d])

with open(os.path.join(OUT, 'ngpl_zone_balance.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['gas_day', 'cycle', 'zone', 'zone_order', 'receipts_dth', 'deliveries_dth', 'net_dth'])
    for (day, c) in sorted(sched):
        for zi, z in enumerate(ZORD):
            r, d = bal.get((day, c, z), [0, 0]); w.writerow([day, CYC[c], ZONES[z], zi + 1, r, d, r - d])
        inj, wd = stor.get((day, c), (0, 0))
        w.writerow([day, CYC[c], 'Storage (system)', 10, wd, inj, wd - inj])

with open(os.path.join(OUT, 'ngpl_storage.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['gas_day', 'cycle', 'injection_dth', 'withdrawal_dth', 'net_withdrawal_dth', 'inj_cap', 'wd_cap'])
    for (day, c), (inj, wd) in sorted(stor.items()):
        w.writerow([day, CYC[c], inj, wd, wd - inj, *live.get(day+"~"+c, {"storage":[0,0,1000000,2000000]})["storage"][2:]])

segs = [l.rstrip('\n').split('|') for l in open(os.path.join(RAW, 'segments.psv'))]
with open(os.path.join(OUT, 'ngpl_segment_flows.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['gas_day', 'cycle', 'seg', 'line', 'description', 'flow_dir', 'design_cap', 'op_cap', 'sched_dth', 'oac_dth', 'util_pct'])
    for line in open(os.path.join(RAW, 'seg_flows.txt')):
        k, v = line.strip().split('='); day, c = k.split('~')
        for j, p in enumerate(v.split(',')[:len(segs)]):
            op, sq = (b36(x) for x in p.split(':')); seg, desc, fd, des = segs[j]
            w.writerow([day, CYC[c], seg, SEGLINE.get(int(seg), ''), desc, fd, des, op, sq, max(op - sq, 0),
                        round(100 * sq / op, 1) if op else ''])
    norm = lambda s: ' '.join(s.split())
    idx = {(s[0], norm(s[1]), s[2]): s for s in segs}
    for l in open(os.path.join(RAW, 'seg_id2.txt')):
        seg, desc, fd, op, sq = l.rstrip('\n').split('|'); op, sq = int(op), int(sq)
        s = idx[(seg, norm(desc), fd)]
        w.writerow(['2026-12-06', 'ID2', seg, SEGLINE.get(int(seg), ''), s[1], fd, s[3], op, sq, max(op - sq, 0),
                    round(100 * sq / op, 1) if op else ''])
    for key,snap in sorted(live.items()):
        day,c = key.split('~')
        for (seg,desc,fd,des),(op,sq) in zip(segs,snap['segments']):
            w.writerow([day,CYC[c],seg,SEGLINE.get(int(seg),''),desc,fd,des,op,sq,max(op-sq,0),
                        round(100*sq/op,1) if op else ''])
print('built', len(sched), 'cycles')
