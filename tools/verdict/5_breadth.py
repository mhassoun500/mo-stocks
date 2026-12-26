# Market breadth: does the share of stocks above their averages say anything about the next weeks, and about the "buy" verdict? Run after 1_fetch.py
import json,random,statistics as st
d=json.load(open('verdict-data.json'));random.seed(3)
for ex,S in d.items():
    days=sorted({x[0] for r in S.values() for x in r});pos={t:i for i,t in enumerate(days)};ab={50:{},200:{}};ret={}
    for s,r in S.items():
        c=[x[4] for x in r]
        for w in(50,200):
            run=sum(c[:w])
            for i in range(w,len(c)):
                run+=c[i]-c[i-w];a=ab[w].setdefault(r[i][0],[0,0]);a[1]+=1;a[0]+=c[i]>run/w
        for i in range(1,len(c)):
            q=c[i]/c[i-1]-1
            if abs(q)<.35: ret.setdefault(r[i][0],[]).append(q)
    full=[t for t in days if ab[200].get(t,[0,0])[1]>=30 and len(ret.get(t,[]))>=30]
    lv=[1]
    for t in full: lv.append(lv[-1]*(1+st.mean(ret[t])))
    B={w:[ab[w][t][0]/ab[w][t][1] for t in full] for w in(50,200)};n=len(full)
    print('==',ex,'stocks',len(S),'sessions',n,'breadth50 median %.2f'%st.median(B[50]))
    for w in(50,200):
        for k in(20,60):
            f=[(B[w][i],lv[i+1+k]/lv[i+1]-1) for i in range(0,n-k-1)]
            def grp(lo,hi): return [(i,y) for i,(b,y) in enumerate(f) if lo<=b<hi]
            out=[]
            for lo,hi in((0,.3),(.3,.5),(.5,.7),(.7,1.01)):
                g=grp(lo,hi);out.append('%4.1f%%(n%d)'%(100*st.mean(y for _,y in g),len(g)) if len(g)>20 else '  -  ')
            # difference below/above half, block bootstrap
            bl=max(20,k);blocks=[f[i:i+bl] for i in range(0,len(f),bl)];D=[]
            for _ in range(1000):
                p=[x for _ in blocks for x in random.choice(blocks)];a=[y for b,y in p if b<.5];c=[y for b,y in p if b>=.5]
                if a and c: D.append(100*(st.mean(c)-st.mean(a)))
            D.sort();a=[y for b,y in f if b<.5];c=[y for b,y in f if b>=.5]
            print(' above MA%d, next %d: <30 %s | 30-50 %s | 50-70 %s | >70 %s || high-low %.2f [%.2f, %.2f]'%(w,k,*out,100*(st.mean(c)-st.mean(a)),D[25],D[-26]))
