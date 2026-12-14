import json, csv, re
p=json.load(open('p.json')); m=json.load(open('meta.json'))
CYC={'1':'Timely','2':'Evening','3':'ID1','4':'ID2','6':'ID3'}
def zone(seg):
    n=int(re.sub(r'\D','',seg))
    if n<=120: return 'Z1 Meeker'
    if n<=150: return 'Z1 Wamsutter'
    if n<=199: return 'Cheyenne Hub'
    if n<=299: return 'Zone 2'
    if n<=399: return 'Zone 3'
    if n<500: return 'Seneca Lateral'
    return 'Overthrust Lease'
ZORD=['Z1 Meeker','Z1 Wamsutter','Cheyenne Hub','Zone 2','Zone 3','Seneca Lateral','Overthrust Lease']
pts=m['points']
def ispool(name): return 'POOL' in name.upper()
def iso(d):
    mo,da,y=d.split('/'); return f"{y}-{int(mo):02d}-{int(da):02d}"
LATEST=sorted(m['lastCap'],key=lambda d:tuple(int(x) for x in d.split('/'))[::-1])[-1]
cap={int(k):int(v) for k,v in (x.split(':') for x in m['lastCap'][LATEST].split(','))}
with open('out/rex_points.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['point_key','loc','name','dir','seg','zone','design_cap','op_cap_12_05_evening','is_pool'])
    for i,(loc,name,d,bidi,seg,des) in enumerate(pts):
        w.writerow([f"{loc}-{d}",loc,name,'Receipt' if d=='R' else 'Delivery',seg,zone(seg),des,cap.get(i,''),'Y' if ispool(name) else 'N'])
bal={}
with open('out/rex_point_sched.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['gas_day','cycle','point_key','loc','name','dir','zone','sched_dth'])
    for k,v in p.items():
        d,c=k.split('~')
        for it in v.split(','):
            i,q=map(int,it.split(':')); loc,name,dr,bidi,seg,des=pts[i]
            w.writerow([iso(d),CYC[c],f"{loc}-{dr}",loc,name,'Receipt' if dr=='R' else 'Delivery',zone(seg),q])
            if ispool(name): continue
            b=bal.setdefault((iso(d),CYC[c],zone(seg)),[0,0]); b[0 if dr=='R' else 1]+=q
with open('out/rex_zone_balance.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['gas_day','cycle','zone','zone_order','receipts_dth','deliveries_dth','net_dth'])
    days=sorted({k[0] for k in bal}); 
    for d in days:
        for c in CYC.values():
            if not any(k[0]==d and k[1]==c for k in bal): continue
            for zi,z in enumerate(ZORD):
                r,dl=bal.get((d,c,z),[0,0]); w.writerow([d,c,z,zi+1,r,dl,r-dl])
with open('out/rex_segment_flows.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['row_key','gas_day','cycle','direction','seg','description','zone','sched_dth','op_cap_dth'])
    for k,v in m['S'].items():
        d,c,dr=k.split('~'); ids=m['segIds'][dr]; vals=v.split(',')
        caps=m['SC'][f"{d}~{dr}"].split(',') if f"{d}~{dr}" in m['SC'] else None
        for j,(seg,desc) in enumerate(ids):
            name='Eastbound' if dr=='E' else 'Westbound'
            w.writerow([f"{iso(d)}|{CYC[c]}|{name}|{seg}",iso(d),CYC[c],name,seg,desc,zone(seg),vals[j],caps[j] if caps else ''])

# also rebuild the 90-day history file (out/rex_history.csv)
import subprocess, sys as _s
subprocess.run([_s.executable, "hist.py"], check=True)
