# Does the verdict beat the market? 1) python 1_fetch.py  2) node 2_run.js  3) python 3_report.py (run in an empty folder)
import sys,json
sys.path.insert(0,__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..','..','app'))
import core,prices,markets
from concurrent.futures import ThreadPoolExecutor
out={}
for ex,size,k in (('SR',None,90),('CA',None,70),('US','500',90)):
    u=markets.get_universe(ex,size); it=u.get('items') or []
    print(ex,len(it),list(it[0]) if it else u,flush=True)
    def one(x):
        try:
            r=prices.fetch_tv(x['symbol'],'US' if ex=='US' else 'XX','5y','1d',True)
            return x['symbol'],r['rows']
        except Exception as e: return x['symbol'],None
    step=max(1,len(it)//k); pick=it[::step][:k]
    with ThreadPoolExecutor(4) as p: got=list(p.map(one,pick))
    out[ex]={s:r for s,r in got if r and len(r)>400}; print(ex,'ok',len(out[ex]),'/',len(pick),flush=True)
    json.dump(out,open('verdict-data.json','w'))
