#!/usr/bin/env python3
"""Merge compact REX pull files (data/pMMDD*.txt) into data/p.json and data/meta.json.

Each line of a pull file is one record, '<type> <key> <value>':
  P M/D/YYYY~cyc   idx:sched,idx:sched,...   scheduled Dth per point (idx = row in meta.json "points")
  C M/D/YYYY       idx:opcap,...             point operating capacity for that gas day  -> meta["lastCap"]
  S M/D/YYYY~cyc~E v1,v2,...                 segment scheduled Dth in meta["segIds"]["E"|"W"] order -> meta["S"]
  K M/D/YYYY~E     c1,c2,...                 segment operating capacity, same order -> meta["SC"]
cyc is the EBB cycle code: 1 Timely, 2 Evening, 3 ID1, 4 ID2, 6 ID3. Later lines overwrite earlier ones.

Usage (from rex/data):  python3 -I ../collector/merge_pull.py p1213.txt [more files...]
Then:                    mkdir -p out && python3 -I ../collector/build.py && cp out/*.csv .
"""
import json, sys

p = json.load(open('p.json')); m = json.load(open('meta.json'))
target = {'P': p, 'C': m['lastCap'], 'S': m['S'], 'K': m['SC']}
n = 0
for path in sys.argv[1:]:
    for line in open(path):
        line = line.strip()
        if not line: continue
        t, key, val = line.split(' ', 2)
        if t not in target: raise SystemExit(f'unknown record type {t!r} in {path}')
        target[t][key] = val; n += 1
json.dump(p, open('p.json', 'w')); json.dump(m, open('meta.json', 'w'), indent=None)
print('merged', n, 'records')
