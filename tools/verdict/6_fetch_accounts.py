# Yearly accounts and ten years of weekly prices, for 6_improvement.py, 7_sectors.py and 8_sector_and_strength.py (run in an empty folder)
import sys,json,time,os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','app'))
import prices,markets
def scan(m,cols,n):
    f=[{"left":"is_primary","operation":"equal","right":True}] if m!='ksa' else []
    return [x['d'] for x in markets.tv_scan(m,{"filter":f,"columns":["name"]+cols,"range":[0,n],"sort":{"sortBy":"market_cap_basic","sortOrder":"desc"},"markets":[m]},timeout=60)['data']]
from concurrent.futures import ThreadPoolExecutor
C=['net_income','total_revenue','total_assets','gross_profit','free_cash_flow','total_debt','earnings_per_share_diluted']
out={}
for m,ex,n,k in(('ksa','SR',420,300),('egypt','CA',300,180),('america','US',500,260)):
    R=scan(m,['exchange','sector','fiscal_period_fy_h','fiscal_period_end_fy']+[c+'_fy_h' for c in C]+[c+'_fy' for c in('total_assets',)],n)
    R=[r for r in R if r[2]!='Finance' and r[2] and r[3] and r[4]]; step=max(1,len(R)/k); R=[R[int(i*step)] for i in range(min(k,len(R)))]
    def one(r):
        sym=r[0]+('.SR' if ex=='SR' else '.CA' if ex=='CA' else '')
        for a in range(2):
            try:
                y=prices.tv_symbol(sym,'US' if ex=='US' else 'XX')
                for c in ([y] if ':' in y else ['NASDAQ:'+y,'NYSE:'+y,'AMEX:'+y]):
                    try: i,b,_=prices.tv_hist(c,'1W',600);return prices.tvdata.bars_to_rows(b,i,False)
                    except prices.tvdata.TVNotFound: pass
                return None
            except Exception as e: err=e
        return None
    t=time.time()
    with ThreadPoolExecutor(4) as p: P=list(p.map(one,R))
    out[ex]={r[0]:dict(sec=r[2],fy=r[3],end=r[4],px=[[x[0],x[4]] for x in q],**{c:r[5+i] for i,c in enumerate(C)}) for r,q in zip(R,P) if q and len(q)>120}
    print(ex,len(R),len(out[ex]),round(time.time()-t),'s','weeks',sorted(len(v['px']) for v in out[ex].values())[len(out[ex])//2] if out[ex] else 0,flush=True)
    json.dump(out,open('verdict-fund.json','w'))
