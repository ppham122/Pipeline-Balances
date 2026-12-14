import json, csv, numpy as np, collections
ab={'IL':'Illinois','TX':'Texas','IA':'Iowa','OK':'Oklahoma','NM':'New Mexico','LA':'Louisiana','AR':'Arkansas','NE':'Nebraska','KS':'Kansas','MO':'Missouri','IN':'Indiana','WI':'Wisconsin'}
C={}
for c in json.load(open('counties.json')):
    C[(c['st'],c['name'].lower().replace('.','').replace(' parish',''))]=c['c']
locs=list(csv.DictReader(open('/mnt/project-files/ngpl/data/ngpl_locations.csv')))
miss=collections.Counter(); bysegs=collections.defaultdict(list); n=0
def key(l):
    nm=l['county'].strip().lower().replace('.','').replace('saint','st').replace(' parish','')
    return (ab.get(l['state']), nm)
for l in locs:
    if not l['state']: continue
    k=key(l)
    if k in C: n+=1; bysegs[l['seg']].append(C[k])
    else: miss[k]+=1
print(n, miss.most_common(20))
ctrl=[((447,1037),(-99.64,35.29)),((870,551),(-91.95,41.36)),((1074,565),(-88.10,41.05)),((1044,718),(-88.98,39.05)),((739,1245),(-94.40,32.65)),((862,1447),(-93.3,29.85)),((899,554),(-91.36,41.28)),((1066,678),(-88.35,39.6)),((1052,672),(-88.62,39.63))]
A=np.array([[x,y,1] for (x,y),_ in ctrl]); B=np.array([ll for _,ll in ctrl])
M,res,_,_=np.linalg.lstsq(A,B,rcond=None)
for (p,ll) in ctrl: print(p, ll, np.round(np.array([*p,1])@M,2))
np.save('M.npy',M)
exec(open('geom.py').read())
SEG['27']=[(762,1207),(890,1050),(950,930),(965,895),(1000,858),(1020,836)]
SEG['9']=[(232,1365),(220,1310),(212,1260),(204,1207)]
for k,v in sorted(SEG.items(),key=lambda a:int(a[0])):
    proj=np.array([[x,y,1] for x,y in v])@M
    pts=np.array(bysegs.get(k,[]))
    d=''
    if len(pts):
        dist=[min(np.hypot(*(proj-p).T)) for p in pts]; d='n=%d med=%.2f max=%.2f'%(len(pts),np.median(dist),max(dist))
    print(k, np.round(proj[0],2), np.round(proj[-1],2), d)
