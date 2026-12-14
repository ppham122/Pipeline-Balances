import datetime as dt, subprocess, time, sys
from pathlib import Path
import cash
def url(day):
    return 'https://www.gasnom.com/ip/SABINE/oauc.cfm?dt='+day.strftime('%m%%2F%d%%2F%Y')+'&type=1'
spot='https://www.eia.gov/dnav/ng/hist/rngwhhdD.htm'
def fetch(link,path,check):
    data=subprocess.check_output(['curl','--max-time','18','-fsSL',link])
    if not all(x.encode() in data for x in check): raise ValueError('unexpected posting')
    path.write_bytes(data)
if __name__=='__main__':
    try: cash.refresh()
    except Exception as e: print("Daily cash refresh failed, retaining archive",e)
    end=dt.date.fromisoformat(sys.argv[1]) if len(sys.argv)>1 else dt.date.today()
    for i in range(int(sys.argv[2]) if len(sys.argv)>2 else 7):
        day=end-dt.timedelta(days=i)
        path=Path('raw',str(day)+'.html')
        if path.exists() and b'Intraday 3' in path.read_bytes(): continue
        try: fetch(url(day),path,['Eff Gas Day',day.strftime('%B %-d, %Y'),'11203','44949'])
        except Exception as e: print(day,e,flush=True)
        time.sleep(1)
    fetch(spot,Path('raw/spot.html'),['Henry Hub Natural Gas Spot Price','B6'])
