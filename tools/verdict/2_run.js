const fs=require('fs');const T=require('../../tests/js/harness.js').load();
const data=JSON.parse(fs.readFileSync('verdict-data.json'));const H=20,obs=[];
const t0=Date.now();
for(const ex in data){for(const s in data[ex]){const D=T.rowsToData(data[ex][s]);const I=T.computeInd(D);const N=D.length;
  for(let e=260;e<N-H-1;e+=5){ // decision uses bars <= e
    const wk=Math.floor(D[e].t/6048e5);
    const A=T.analyzeCore(D,I,{end:e+1,span:250,sens:5,zoneCount:6,stopMult:T.P.ana.stopMult});if(!A)continue;
    const o=D[e+1].o||D[e].c,f=D[e+1+H-1].c/o-1;if(!isFinite(f)||Math.abs(f)>1.5)continue;
    const q=T.setupScore(D,I,A,e);let hit=null;
    if(A.stance==='buy'&&o>A.stop&&o<A.t1){for(let j=e+1;j<=Math.min(N-1,e+30);j++){if(D[j].l<=A.stop){hit=0;break}if(D[j].h>=A.t1){hit=1;break}}}
    obs.push({ex,s,wk,st:A.stance,c:A.dirStrength,q:q&&q.score,f,hit,rr:A.rr});}}
  console.error(ex,obs.length,Date.now()-t0);}
// market-relative by week
const g={};for(const x of obs){const k=x.ex+x.wk;(g[k]=g[k]||[]).push(x.f);}
for(const x of obs){const a=g[x.ex+x.wk];x.r=a.length>=10?x.f-a.reduce((p,c)=>p+c,0)/a.length:null;}
fs.writeFileSync('verdict-obs.json',JSON.stringify(obs));
