# Do the strongest sectors keep leading, and does a stock's rank inside its sector matter? weekly prices, 10 years Run after 6_fetch_accounts.py
import json,random,statistics as st,os
d=json.load(open('verdict-fund.json'));random.seed(5);W=7*864e5
def ci(xs,b):
    g={}
    for t,v in xs:g.setdefault(t//b,[]).append(v)
    ks=list(g);B=[]
    for _ in range(1000):
        p=[v for k in random.choices(ks,k=len(ks)) for v in g[k]];B.append(100*st.mean(p))
    B.sort();return '%.2f%% [%.2f, %.2f]'%(100*st.mean(v for _,v in xs),B[25],B[974])
for ex,X in d.items():
    P={s:{int(t//W):c for t,c in x['px']} for s,x in X.items()};wk=sorted({w for p in P.values() for w in p})[27:-13]
    for look in(13,26):
        for hold in(4,12):
            hi,lo,ins=[],[],[]
            for w in wk[::2]:
                S={}
                for s,p in P.items():
                    if all(k in p for k in(w,w-look,w+hold)) and p[w-look]>0:
                        m,f=p[w]/p[w-look]-1,p[w+hold]/p[w]-1
                        if abs(f)<1.5:S.setdefault(X[s]['sec'],[]).append((m,f))
                S={k:v for k,v in S.items() if len(v)>=4}
                if len(S)<5:continue
                al=st.mean(f for v in S.values() for _,f in v);q=sorted(S.values(),key=lambda v:st.median(m for m,_ in v));n=max(1,len(q)//4)
                hi.append((w,st.mean(f for v in q[-n:] for _,f in v)-al));lo.append((w,st.mean(f for v in q[:n] for _,f in v)-al))
                z=[]
                for v in S.values():
                    u=sorted(v);k=max(1,len(u)//3);z.append(st.mean(f for _,f in u[-k:])-st.mean(f for _,f in v))
                ins.append((w,st.mean(z)))
            print(ex,'look',look,'hold',hold,'n',len(hi),'| top sectors',ci(hi,13),'| weak',ci(lo,13),'| leaders inside sector',ci(ins,13))
