import csv,re,json,html,datetime as dt
from pathlib import Path
from fetch import url,spot
def rows(file):
    for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',file.read_text(encoding='latin1'),re.S|re.I):
        yield [' '.join(html.unescape(re.sub('<[^>]+>','',v)).split()) for v in re.findall(r'<td\b[^>]*>(.*?)</td>',row,re.S|re.I)]
import cash
quotes=cash.load()
prices={}
for r in rows(Path('raw/spot.html')):
    if len(r)==6 and re.match(r'20\d\d [A-Z]',r[0]):
        start=dt.datetime.strptime(r[0].split(' to ')[0],'%Y %b-%d').date()
        for i,v in enumerate(r[1:]):
            if re.fullmatch(r'\d+\.\d+',v):prices[str(start+dt.timedelta(days=i))]=float(v)
ng={}
for r in csv.DictReader(open('raw/ngpl.csv')):
    ng.setdefault(r['gas_day'],{})[r['cycle']]=int(r['sched_dth'])
data={}
out=csv.writer(open('meters.csv','w',newline=''))
out.writerow('gas_day cycle posted_ct scope name loc direction design operating scheduled oac IT source'.split())
summary=csv.writer(open('balance.csv','w',newline=''))
summary.writerow('gas_day cycle hh_in hh_out hh_net other_in other_out system_net spot_usd_mmbtu delivery_cash_usd_mmbtu proxy_usd_mmbtu price_status observation_used package_start package_end'.split())
for file in sorted(Path('raw').glob('????-??-??.html')):
    d=file.stem
    day=dt.date.fromisoformat(d)
    table=list(rows(file))
    meta={r[0]:r[1] for r in table if len(r)==2}
    assert meta['Eff Gas Day/Time:'].startswith(day.strftime('%B %-d, %Y')+' ')
    cycle=meta['Cycle Indicator Description:']
    posted=meta['Posting Date/Time:']
    meters=[]
    seen=set()
    for r in table:
        if len(r)<11 or not r[1].isdigit():continue
        name=r[0] or name
        loc,side=r[1],r[5]
        assert side in 'RD' and (loc,side) not in seen and (r[0] or meters[-1]['loc']==loc)
        seen.add((loc,side))
        design,cap,q,oac=[int(v.replace(',','')) for v in r[7:11]]
        hh=bool(re.search(r'\bHH\b',name))
        meters.append(dict(name=name,loc=loc,s=side,cap=cap,q=q,oac=oac,hh=hh,it=r[11]))
        out.writerow([d,cycle,posted,'HH' if hh else 'Other',name,loc,side,design,cap,q,oac,r[11],url(day)])
    assert len(meters)>=40 and sum(m['hh'] for m in meters)==21,(d,len(meters),sum(m['hh'] for m in meters))
    a,b,c,e=[sum(m['q'] for m in meters if m['hh']==h and m['s']==s) for h in (True,False) for s in 'RD']
    px=cash.match(day,prices,quotes)
    print(d,cycle,px['kind'],px['price'])
    summary.writerow([d,cycle,a,b,a-b,c,e,a-b+c-e,prices.get(d),
                     px['price'] if px['kind']=='delivery' else None,
                     px['price'] if px['kind']=='proxy' else None,
                     px['kind'],px['obs'],px['start'],px['end']])
    data[d]=dict(cycle=cycle,posted=posted,meters=meters,history=prices.get(d),**px,source=url(day),ng=ng.get(d,{}))
assert any(v['price'] for v in data.values())
if Path('template.html').exists():
    Path('Henry Hub.html').write_text(Path('template.html').read_text().replace('DATA_HERE',json.dumps(data).replace('<',r'\u003c')).replace('EIA_URL',spot))
