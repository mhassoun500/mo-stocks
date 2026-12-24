import json,random,statistics as st
o=[x for x in json.load(open('verdict-obs.json')) if x['r'] is not None]
random.seed(1)
def ci(xs):   # cluster by month within market
    g={}
    for x in xs: g.setdefault((x['ex'],x['wk']//4),[]).append(x['r'])
    ks=list(g); b=[]
    for _ in range(600):
        p=[g[random.choice(ks)] for _ in ks]; n=sum(map(len,p)); b.append(sum(map(sum,p))/n)
    b.sort(); return b[15]*100,b[584]*100
def show(n,xs):
    if len(xs)<40: print(n,len(xs)); return
    h=[x['hit'] for x in xs if x['hit'] is not None]
    lo,hi=ci(xs)
    print(f"{n:22} n={len(xs):6} abs={st.mean(x['f'] for x in xs)*100:6.2f}% rel={st.mean(x['r'] for x in xs)*100:6.2f}% [{lo:.2f},{hi:.2f}] up={sum(x['f']>0 for x in xs)/len(xs)*100:.0f}% beat={sum(x['r']>0 for x in xs)/len(xs)*100:.0f}%"+(f" t1first={sum(h)/len(h)*100:.0f}% of {len(h)}" if h else ''))
for ex in ['SR','CA','US',None]:
    X=[x for x in o if ex is None or x['ex']==ex]; print('==',ex or 'ALL')
    for s in ('buy','neutral','sell'): show(s,[x for x in X if x['st']==s])
B=[x for x in o if x['st']=='buy']
for a,b in ((0,78),(78,82),(82,86),(86,101)): show(f'buy conf {a}-{b}',[x for x in B if a<=x['c']<b])
for a,b in ((0,50),(50,70),(70,101)): show(f'buy quality {a}-{b}',[x for x in B if x['q'] is not None and a<=x['q']<b]); show(f'any quality {a}-{b}',[x for x in o if x['q'] is not None and a<=x['q']<b])
