#!/usr/bin/env python3
"""Build out/rex_history.csv: daily final-cycle (ID3, else latest posted) flow at key REX meters and
compressor segments, from the 90-day EBB backfill (pull/hist_*.txt, MDth) plus the stored cycle data (p.json/meta.json)."""
import json, csv, glob, datetime as dt

KP = ['42234|R', '44962|R', '45222|R', '44413|D', '44418|D', '44419|D', '44420|D', '44423|D', '44425|D', '44472|D', '44497|D']
KSE = ['100', '130', '160', '200', '240', '250', '260', '280', '300', '310', '320W', '340', '370', '380', '390']
KSW = ['100', '130', '160', '200', '240', '250', '260', '280', '300', '310', '320E', '340', '370', '380', '390', '740', '750']
CYO = ['1', '2', '3', '4', '6']

m = json.load(open('meta.json'))
p = json.load(open('p.json'))
PTS = [q[0] + '|' + q[2] for q in m['points']]
PNAME = {q[0] + '|' + q[2]: q[1] for q in m['points']}
SEGE = [s[0] for s in m['segIds']['E']]
SEGW = [s[0] for s in m['segIds']['W']]
SDESC = {('E', s[0]): s[1] for s in m['segIds']['E']}
SDESC.update({('W', s[0]): s[1] for s in m['segIds']['W']})

rows = {}  # (iso day, key) -> [sched_mdth, cap_mdth]
def iso(d):
    mo, da, yr = d.split('/'); return dt.date(int(yr), int(mo), int(da)).isoformat()

# 1) backfill lines: day|points|segE|segW|caps ('=' repeats previous caps)
last = None
for f in sorted(glob.glob('pull/hist_*.txt')):
    for line in open(f).read().strip().split('\n'):
        d, pv, se, sw, kk = line.split('|')
        if kk == '=': kk = last
        last = kk
        ke, kw = kk.split('/')
        day = iso(d)
        for k, v in zip(KP, pv.split(',')):
            if v != '': rows[(day, 'P:' + k)] = [float(v), None]
        for s, v, c in zip(KSE, se.split(','), ke.split(',')):
            if v != '': rows[(day, 'E:' + s)] = [float(v), float(c) if c else None]
        for s, v, c in zip(KSW, sw.split(','), kw.split(',')):
            if v != '': rows[(day, 'W:' + s)] = [float(v), float(c) if c else None]

# 2) stored cycle data: take the latest cycle posted for each day
days = {}
for key in p:
    d, c = key.split('~'); days.setdefault(d, []).append(c)
for d, cs in days.items():
    c = max(cs, key=CYO.index); day = iso(d)
    vals = dict(kv.split(':') for kv in p[f'{d}~{c}'].split(',') if kv)
    for k in KP:
        i = PTS.index(k); rows[(day, 'P:' + k)] = [int(vals.get(str(i), 0)) / 1000, None]
    for dirn, ids, keep in (('E', SEGE, KSE), ('W', SEGW, KSW)):
        s = m['S'].get(f'{d}~{c}~{dirn}')
        if not s: continue
        sv = s.split(','); cv = (m['SC'].get(f'{d}~{dirn}') or '').split(',')
        for sid in keep:
            j = ids.index(sid)
            cap = float(cv[j]) / 1000 if len(cv) > j and cv[j] else None
            rows[(day, f'{dirn}:{sid}')] = [int(sv[j]) / 1000, cap]

LAB = {}
for k in KP: LAB['P:' + k] = (PNAME[k], 'Receipt' if k.endswith('R') else 'Delivery', 'meter')
for s in KSE: LAB['E:' + s] = (f'{s} {SDESC[("E", s)]}', 'Eastbound', 'segment')
for s in KSW: LAB['W:' + s] = (f'{s} {SDESC[("W", s)]}', 'Westbound', 'segment')

with open('out/rex_history.csv', 'w', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['gas_day', 'item', 'kind', 'label', 'direction', 'sched_mdth', 'op_cap_mdth'])
    for (day, k), (v, c) in sorted(rows.items()):
        lab, dirn, kind = LAB[k]
        w.writerow([day, k, kind, lab, dirn, round(v, 1), '' if c is None else round(c, 1)])
print(len(rows), 'rows', min(r[0] for r in rows), max(r[0] for r in rows))
