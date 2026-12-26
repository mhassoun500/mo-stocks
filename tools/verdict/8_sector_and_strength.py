# Saudi market: does sector strength add to the stock's own strength (12 months without the last)? next 12 weeks and 4 weeks
import json,random,statistics as st
d=json.load(open('verdict-fund.json'))['SR'];random.seed(6);W=7*864e5
P={s:{int(t//W):c for t,c in x['px']} for s,x in d.items()};wk=sorted({w for p in P.values() for w in p})[54:-13]
def ci(xs):
    g={}
    for t,v in xs:g.setdefault(t//13,[]).append(v)
    ks=list(g);B=[]
    for _ in range(1000):B.append(100*st.mean(v for k in random.choices(ks,k=len(ks)) for v in g[k]))
    B.sort();return '%.2f%% [%.2f, %.2f]'%(100*st.mean(v for _,v in xs),B[25],B[974])
for hold in(4,12):
    R={k:[] for k in('rs only','rs+sector','sector only','gain')}
    for w in wk[::2]:
        L=[]
        for s,p in P.items():
            if all(k in p for k in(w,w-26,w-4,w-52,w+hold)):
                f=p[w+hold]/p[w]-1
                if abs(f)<1.5:L.append([d[s]['sec'],p[w-4]/p[w-52]-1,p[w]/p[w-26]-1,f])
        if len(L)<60:continue
        S={}
        for x in L:S.setdefault(x[0],[]).append(x[2])
        m={k:st.median(v) for k,v in S.items() if len(v)>=4};q=sorted(m,key=m.get);sr={k:i/(len(q)-1) for i,k in enumerate(q)}
        L=[x for x in L if x[0] in sr];L.sort(key=lambda x:x[1])
        for i,x in enumerate(L):x.append(i/(len(L)-1))
        al=st.mean(x[3] for x in L);n=max(5,len(L)//10)
        top=lambda f:st.mean(x[3] for x in sorted(L,key=f)[-n:])-al
        a,b,c=top(lambda x:x[4]),top(lambda x:(x[4]+sr[x[0]])/2),top(lambda x:sr[x[0]]+x[4]*1e-3)
        for k,v in zip(R,(a,b,c,b-a)):R[k].append((w,v))
    print('hold',hold,len(R['gain']),{k:ci(v) for k,v in R.items()})
