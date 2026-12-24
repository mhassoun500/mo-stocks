# Do the strongest stocks of the year, or those nearest their 52-week high, beat their market? Run after 1_fetch.py
import json,random,statistics as st
d=json.load(open('verdict-data.json')); random.seed(2)
obs=[]
for ex,S in d.items():
    for s,r in S.items():
        c=[x[4] for x in r]; h=[x[2] or x[4] for x in r]; o=[x[1] or x[4] for x in r]
        for e in range(260,len(r)-61,5):
            hi=max(h[e-250:e+1]); m=c[e-20]/c[e-250]-1
            f={k:c[e+k]/o[e+1]-1 for k in(20,60)}
            if any(abs(v)>1.5 for v in f.values()): continue
            obs.append(dict(ex=ex,wk=r[e][0]//(7*864*10**5),near=c[e]/hi,mom=m,**{'f%d'%k:v for k,v in f.items()}))
G={}
for x in obs: G.setdefault((x['ex'],x['wk']),[]).append(x)
use=[]
for g in G.values():
    if len(g)<20: continue
    for k in('near','mom'):
        t=sorted(g,key=lambda x:x[k])
        for i,x in enumerate(t): x['r'+k]=i/(len(t)-1)
    for k in(20,60):
        a=st.mean(x['f%d'%k] for x in g)
        for x in g: x['x%d'%k]=x['f%d'%k]-a
    use+=g
def ci(xs,k,b):
    g={}
    for x in xs: g.setdefault((x['ex'],x['wk']//b),[]).append(x['x%d'%k])
    ks=list(g);B=[]
    for _ in range(500):
        p=[g[random.choice(ks)] for _ in ks];B.append(sum(map(sum,p))/sum(map(len,p))*100)
    B.sort();return B[12],B[487]
def show(n,xs):
    t=n.ljust(26)+f'n={len(xs):6}'
    for k,b in((20,4),(60,13)):
        lo,hi=ci(xs,k,b);t+=f"  {k}d {st.mean(x['x%d'%k] for x in xs)*100:5.2f}% [{lo:.2f},{hi:.2f}]"
    print(t)
for ex in(None,'SR','CA','US'):
    X=[x for x in use if ex in(None,x['ex'])];print('==',ex or 'ALL')
    show('near 52w top fifth',[x for x in X if x['rnear']>=.8]);show('near 52w bottom fifth',[x for x in X if x['rnear']<=.2])
    show('12-1 momentum top fifth',[x for x in X if x['rmom']>=.8]);show('both top fifth',[x for x in X if x['rmom']>=.8 and x['rnear']>=.8])
