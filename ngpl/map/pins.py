import json, csv, numpy as np, collections
ab={'IL':'Illinois','TX':'Texas','IA':'Iowa','OK':'Oklahoma','NM':'New Mexico','LA':'Louisiana','AR':'Arkansas','NE':'Nebraska','KS':'Kansas','MO':'Missouri','IN':'Indiana','WI':'Wisconsin'}
norm=lambda s:s.lower().replace('.','').replace(' parish','').replace(' ','').replace('saint','st')
C={}
for c in json.load(open('counties.json')): C[(c['st'],norm(c['name']))]=c['c']
G=json.load(open('segll.json')); M=np.array(G['M']); seg={k:np.array(v) for k,v in G['seg'].items()}
feat=lambda x,y:[1,x,y,x*x,x*y,y*y]; tr=lambda p:[round(float(v),3) for v in np.array(feat(*p))@M]
locs=list(csv.DictReader(open('/mnt/project-files/ngpl/data/ngpl_locations.csv')))
def dens(v,n=40):
    out=[]
    for a,b in zip(v,v[1:]):
        for t in np.linspace(0,1,n,endpoint=False): out.append(a+(b-a)*t)
    out.append(v[-1]); return np.array(out)
D={k:dens(v) for k,v in seg.items()}
# market segments: chain of point county centroids from the Joliet end
mk={}
hub=np.array(seg['28'][-1])
groups=collections.defaultdict(list)
for l in locs:
    k=(ab.get(l['state']),norm(l['county']))
    if l['seg'] and int(l['seg'])>=30 and k in C: groups[l['seg']].append(tuple(C[k]))
for s,pts in groups.items():
    m=np.mean(np.array(pts),axis=0)
    if np.hypot(*(m-hub))<0.08: m=hub+np.array([0.12*np.cos(int(s)),0.12*np.sin(int(s))])
    mk[s]=[[round(float(hub[0]),3),round(float(hub[1]),3)],[round(float(m[0]),3),round(float(m[1]),3)]]
for s in mk: D[s]=dens(np.array(mk[s]),20) if len(mk[s])>1 else np.array(mk[s])
pins={}; grp=collections.defaultdict(int); stats=collections.Counter()
for l in locs:
    k=(ab.get(l['state']),norm(l['county'])); s=l['seg']
    if k not in C:
        if s in D:
            j=grp[('n',s)]; grp[('n',s)]+=1; n=len(D[s]); i=int(n*(0.5+((j+1)//2)*(1 if j%2 else -1)*0.06))%n
            p=D[s][i]; pins[l['loc']]=[round(float(p[0]),3),round(float(p[1]),3),1]; stats['approx']+=1
        else: stats['nocounty']+=1
        continue
    c=np.array(C[k])
    if s in D:
        d=np.hypot(*(D[s]-c).T); i=int(d.argmin())
        if d[i]<0.7:
            g=(s,i); j=grp[g]; grp[g]+=1
            # spread pins in the same spot along the line
            off=((j+1)//2)*(1 if j%2 else -1)*3; i2=max(0,min(len(D[s])-1,i+off))
            p=D[s][i2]; pins[l['loc']]=[round(float(p[0]),3),round(float(p[1]),3)]; stats['snapped']+=1; continue
    j=grp[('c',k)]; grp[('c',k)]+=1; a=j*2.4; r=0.04*np.sqrt(j)
    pins[l['loc']]=[round(float(c[0]+r*np.cos(a)),3),round(float(c[1]+r*np.sin(a)),3)]; stats['county']+=1
print(stats, len(pins))
stor=[[n,*tr(p)] for n,p in [('Sayre',(447,1037)),('North Lansing',(739,1245)),('Keota',(870,551)),('Columbus Junction',(899,554)),('Herscher',(1074,565)),('Loudon',(1044,718)),('Cooks Mills',(1066,678))]]
csx={'167':(204,1207),'168':(230,1135),'169':(290,1065),'111':(330,1007),'154':(390,1011),'156':(500,1052),'159':(467,936),'103':(435,858),'104':(495,788),'194':(524,754),'105':(559,715),'195':(584,681),'106':(614,642),'196':(644,609),'107':(684,581),'198':(810,567),'110':(962,542),'801':(569,1100),'802':(681,1175),'394':(762,1207),'302':(706,1433),'341':(552,1614),'301':(654,1495),'300':(605,1550),'342':(795,1466),'343':(753,1445),'346':(862,1451),'353':(740,1352),'304':(753,1259),'308':(960,952),'309':(1000,860),'310':(1027,765),'311':(1052,664),'312':(1055,582)}
cs=[[k,*tr(p)] for k,p in csx.items()]
json.dump({'seg':G['seg'],'mkt':mk,'pins':pins,'stor':stor,'cs':cs},open('geo_core.json','w'),separators=(',',':'))
