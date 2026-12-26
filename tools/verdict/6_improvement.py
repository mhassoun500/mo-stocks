# Does the yearly improvement score of the accounts say anything about the next 12 months? Score known 4 months after the year ends. Run after 6_fetch_accounts.py
import json,random,statistics as st,os
d=json.load(open('verdict-fund.json'));random.seed(4);DAY=864e5
def pts(x,i):
    g=lambda k,j:(x[k] or [])[j] if x[k] and j<len(x[k]) else None
    v={k:(g(k,i),g(k,i+1)) for k in('net_income','total_revenue','total_assets','gross_profit','free_cash_flow','total_debt','earnings_per_share_diluted')}
    n,r,a,gp,f,t,e=v.values();P=[]
    ok=lambda *z:all(q is not None for q in z)
    add=lambda c,b:P.append(b if c else None)
    add(ok(n[0]),ok(n[0]) and n[0]>0);add(ok(f[0]),ok(f[0]) and f[0]>0)
    A=ok(*a) and a[0]>0 and a[1]>0
    add(ok(*n) and A,A and ok(*n) and n[0]/a[0]>n[1]/a[1]);add(ok(f[0],n[0]),ok(f[0],n[0]) and f[0]>n[0])
    add(ok(*t) and A,A and ok(*t) and (t[0]/a[0]<t[1]/a[1] or t[0]==0))
    R=ok(*r) and r[0]>0 and r[1]>0
    add(ok(*gp) and R,R and ok(*gp) and gp[0]/r[0]>gp[1]/r[1]);add(R and A,R and A and r[0]/a[0]>r[1]/a[1])
    S=ok(*n,*e) and all(e) and all(q!=0 for q in n)
    add(S,S and 0<(n[0]/e[0]) <= 1.02*(n[1]/e[1]))
    return P
obs=[]
for ex,X in d.items():
    for s,x in X.items():
        px=x['px'];end=x['end']*1000
        for i in range(0,len(x['fy'])-1):
            t0=end-i*365.25*DAY+122*DAY
            j=next((k for k,(t,_) in enumerate(px) if t>=t0),None)
            if j is None or j<1 or px[0][0]>t0-7*DAY or j+52>=len(px): continue
            P=pts(x,i);k=[p for p in P if p is not None]
            if len(k)<6: continue
            r=px[j+52][1]/px[j][1]-1;h=px[j+26][1]/px[j][1]-1
            if abs(r)>4: continue
            obs.append(dict(ex=ex,y=int(x['fy'][i]),s=sum(k)/len(k),r=r,h=h,P=P))
G={}
for o in obs:G.setdefault((o['ex'],o['y']),[]).append(o)
use=[]
for g in G.values():
    if len(g)<25: continue
    a,b=st.mean(o['r'] for o in g),st.mean(o['h'] for o in g)
    for o in g:o['xr'],o['xh']=o['r']-a,o['h']-b
    use+=g
def ci(xs,k):
    g={}
    for o in xs:g.setdefault((o['ex'],o['y']),[]).append(o[k])
    ks=list(g);B=[]
    for _ in range(1000):
        p=[random.choices(g[c],k=len(g[c])) for c in random.choices(ks,k=len(ks))];B.append(100*sum(map(sum,p))/sum(map(len,p)))
    B.sort();return B[25],B[974]
def show(n,xs):
    if len(xs)<30:print(n,len(xs));return
    a,b=ci(xs,'xr'),ci(xs,'xh')
    print(f"{n:16} n={len(xs):5} 6m {100*st.mean(o['xh'] for o in xs):6.2f}% [{b[0]:.2f},{b[1]:.2f}] 12m {100*st.mean(o['xr'] for o in xs):6.2f}% [{a[0]:.2f},{a[1]:.2f}] median {100*st.median(o['xr'] for o in xs):.1f}% loss>20% {100*sum(o['r']<-.2 for o in xs)/len(xs):.0f}%")
for ex in('SR','CA','US',None):
    X=[o for o in use if ex in(None,o['ex'])];print('==',ex or 'ALL','years',sorted({o['y'] for o in X}))
    show('low  <=3/8',[o for o in X if o['s']<=.4]);show('mid',[o for o in X if .4<o['s']<.74]);show('high >=6/8',[o for o in X if o['s']>=.74])
print('each check, yes minus no, 12m:')
for i,nm in enumerate(('profit','fcf>0','roa up','fcf>ni','debt down','margin up','turnover up','no dilution')):
    print(nm,*[ '%s %.1f'%(ex,100*(st.mean(o['xr'] for o in use if o['ex']==ex and o['P'][i])-st.mean(o['xr'] for o in use if o['ex']==ex and o['P'][i] is False))) for ex in('SR','CA','US')])
