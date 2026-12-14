import json, csv, numpy as np, collections
ab={'IL':'Illinois','TX':'Texas','IA':'Iowa','OK':'Oklahoma','NM':'New Mexico','LA':'Louisiana','AR':'Arkansas','NE':'Nebraska','KS':'Kansas','MO':'Missouri','IN':'Indiana','WI':'Wisconsin'}
norm=lambda s:s.lower().replace('.','').replace(' parish','').replace(' ','').replace('saint','st')
C={}
for c in json.load(open('counties.json')): C[(c['st'],norm(c['name']))]=c['c']
locs=list(csv.DictReader(open('/mnt/project-files/ngpl/data/ngpl_locations.csv')))
exec(open('geom.py').read())
SEG['27']=[(762,1207),(890,1050),(950,930),(965,895),(1000,858),(1020,836)]
SEG['9']=[(232,1365),(220,1310),(212,1260),(204,1207)]
for k in ['6','5','16','22','20','21','18']: SEG[k]=SEG[k][::-1]
pairs=[]; miss=collections.Counter(); loc_ll={}
for l in locs:
    k=(ab.get(l['state']),norm(l['county']))
    if k in C: loc_ll[l['loc']]=C[k]; 
    elif l['state']: miss[k]+=1
    if k in C and l['seg'] in SEG: pairs.append((l['seg'],np.array(C[k])))
print('placed',len(loc_ll),'miss',sum(miss.values()))
ctrl=[((447,1037),(-99.64,35.29)),((870,551),(-91.95,41.36)),((1074,565),(-88.10,41.05)),((1044,718),(-88.98,39.05)),((739,1245),(-94.40,32.65)),((862,1447),(-93.3,29.85)),((899,554),(-91.36,41.28)),((1066,678),(-88.35,39.6)),((1052,672),(-88.62,39.63))]
feat=lambda x,y:[1,x,y,x*x,x*y,y*y]
def fitM(P,L,w):
    A=np.array([feat(*p) for p in P])*np.array(w)[:,None]; B=np.array(L)*np.array(w)[:,None]
    return np.linalg.lstsq(A,B,rcond=None)[0]
tr=lambda M,p:np.array(feat(*p))@M
M=fitM([c[0] for c in ctrl],[c[1] for c in ctrl],[1]*len(ctrl))
def dens(v,n=20):
    out=[]
    for a,b in zip(v,v[1:]):
        for t in np.linspace(0,1,n,endpoint=False): out.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t))
    out.append(v[-1]); return out
D={k:dens(v) for k,v in SEG.items()}
for it in range(6):
    P=[c[0] for c in ctrl]; L=[c[1] for c in ctrl]; W=[3]*len(ctrl)
    errs=[]
    for k,ll in pairs:
        pts=D[k]; proj=np.array([tr(M,p) for p in pts]); d=np.hypot(*(proj-ll).T); i=d.argmin(); errs.append(d[i])
        P.append(pts[i]); L.append(ll); W.append(1 if d[i]<1.5 else 0.2)
    print(it, 'median err %.3f p90 %.3f'%(np.median(errs),np.percentile(errs,90)))
    M=fitM(P,L,W)
for (p,ll) in ctrl: print(ll, np.round(tr(M,p),2))
segll={k:[list(np.round(tr(M,p),3)) for p in v] for k,v in SEG.items()}
json.dump({'seg':segll,'M':M.tolist()},open('segll.json','w'))
