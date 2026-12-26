/* ================= market breadth and sectors, yearly improvement, liquidity and costs, results, anchored average price (2.27)
   All of it was checked on past data before it was written (tools/verdict 5-8). None of it changes the verdict or the order of
   the opportunities: the differences in return were within chance, or already held by the relative strength. ================= */

/* ---------- market breadth and sector strength ---------- */
const BR={};
async function brLoad(ex){const x=BR[ex];if(x&&Date.now()-x.t<10*60000)return x.d;const d=await api('/api/breadth',{ex}).catch(()=>null);if(d&&d.ok)BR[ex]={t:Date.now(),d};return d&&d.ok?d:x?x.d:d;}
function brLevel(a50){return a50==null?null:a50<30?['ضعيف','r']:a50<50?['أقل من النصف','']:a50<70?['أكثر من النصف','n']:['واسع','s'];}
/* the change of the share above the 50-day average against the last line at least five days older */
function brTrend(hist){const h=hist||[];if(h.length<2)return null;const l=h[h.length-1],t=Date.parse(l[0]);for(let i=h.length-2;i>=0;i--)if(t-Date.parse(h[i][0])>=5*DAY)return+(l[1]-h[i][1]).toFixed(1);return null;}
const brPts=v=>v==null?'—':'<span class="chg '+(v>=0?'up':'dn')+'">'+NUM((v>0?'+':'')+v.toFixed(1)+'%')+'</span>';
function brHTML(ex,d){
  let h='<div class="br-mk"><h3>'+esc(_t(SESSIONS[ex].ar))+(d&&d.ok?' <span class="kind '+brLevel(d.a50)[1]+'">'+esc(_t(brLevel(d.a50)[0]))+'</span>':'')+'</h3>';
  if(!d||!d.ok)return h+'<p class="small muted">'+esc(_t(d&&d.error||'تعذّر جلب حالة السوق الآن.'))+'</p></div>';
  const bar=(k,v)=>'<div class="rk-row"><span>'+esc(_t(k))+'</span>'+rkBar(v||0,false)+'<b>'+(v==null?'—':NUM(v.toFixed(0)+'%'))+'</b></div>',tr=brTrend(d.hist);
  h+=bar('فوق متوسط 50 يومًا',d.a50)+bar('فوق متوسط 200 يوم',d.a200)
    +'<p class="small">'+esc(_t('آخر جلسة'))+': '+esc(_t('صعد'))+' '+NUM(d.up)+' · '+esc(_t('هبط'))+' '+NUM(d.down)+'<br>'+esc(_t('قمم سنوية'))+' '+NUM(d.hi)+' · '+esc(_t('قيعان سنوية'))+' '+NUM(d.lo)
    +(tr!=null?'<br>'+esc(_t('التغير خلال أسبوع (نقطة)'))+' '+foPts(tr):'')+'</p>';
  if(d.a50<30)h+='<p class="small">'+esc(_t('التقلب اليومي في مثل هذه الحالة كان أوسع من المعتاد.'))+'</p>';
  if(d.sectors.length)h+='<details><summary class="small">'+esc(_t('قوة القطاعات'))+' ('+NUM(d.sectors.length)+')</summary><div class="tbl-wrap"><table><thead><tr><th>'+esc(_t('القطاع'))+'</th><th>'+esc(_t('3 أشهر'))+'</th><th>'+esc(_t('6 أشهر'))+'</th></tr></thead><tbody>'
    +d.sectors.map(s=>'<tr><td>'+esc(EN?s.k:s.ar)+' <span class="small muted">('+NUM(s.n)+')</span></td><td>'+brPts(s.r3)+'</td><td>'+brPts(s.r6)+'</td></tr>').join('')+'</tbody></table></div><p class="small muted">'+esc(_t('أداء السهم الأوسط في القطاع مطروحًا منه أداء السهم الأوسط في السوق.'))+'</p></details>';
  return h+'</div>';}
async function renderBreadth(){
  const box=$('#brBox');if(!box||!LOCAL)return;
  await Promise.all(['SR','CA','US'].map(async ex=>{const el=$('[data-br="'+ex+'"]',box);if(!el)return;const d=await brLoad(ex);el.innerHTML=brHTML(ex,d);}));}
/* a stock's place in its sector, by the change of six months */
function sectorPlace(d,code){const r=d&&d.ok&&(d.rank[code]||d.rank[code.replace('-','.')]);if(!r)return null;const i=d.sectors.findIndex(s=>s.k===r[0]);return{sec:d.sectors[i],pos:i+1,of:d.sectors.length,rank:r[1],n:r[2],pct:r[2]>1?Math.round((r[2]-r[1])/(r[2]-1)*100):null};}

/* ---------- the yearly improvement of the accounts ---------- */
const IMP_AR={profit:'ربح صافٍ في السنة',cash:'تدفق نقدي حر موجب',roa:'العائد على الأصول تحسّن',quality:'النقد الحر أكبر من الربح المعلن',debt:'الديون إلى الأصول انخفضت',margin:'هامش الربح الإجمالي تحسّن',turnover:'المبيعات إلى الأصول تحسّنت',shares:'لا زيادة في عدد الأسهم'};
function impHTML(m){
  if(!m)return null;const bad=Object.keys(m.p).filter(k=>!m.p[k]),good=Object.keys(m.p).filter(k=>m.p[k]);
  return NUM(m.s+' / '+m.of)+' · '+esc(_t('حسابات سنة'))+' '+NUM(m.y)+(good.length?'<br>'+esc(_t('تحقق'))+': '+good.map(k=>esc(_t(IMP_AR[k]))).join(' · '):'')+(bad.length?'<br><span class="muted">'+esc(_t('لم يتحقق'))+': '+bad.map(k=>esc(_t(IMP_AR[k]))).join(' · ')+'</span>':'');}

/* ---------- liquidity and the cost of a trade ---------- */
/* the usual money traded a day: the median of the last twenty sessions, so one big block trade does not change it */
function dayValue(D){const v=(D||[]).slice(-21,-1).map(d=>d.c*(d.v||0)).sort((a,b)=>a-b);return v.length>=15&&v[v.length>>1]>0?v[v.length>>1]:null;}
/* a trade against that: up to 1% of a day passes unnoticed, above 5% it is better split over days */
function liqOf(value,dv){if(!(value>0)||!(dv>0))return null;const p=value/dv;return{p,days:Math.ceil(p/0.05-1e-9),lvl:p<=0.01?'ok':p<=0.05?'mid':'low'};}
const liqPct=p=>p<0.0001?NUM('< 0.01%'):NUM((p*100).toFixed(p<0.01?2:1)+'%');
const LIQ_AR={ok:['سيولة مريحة لهذا الحجم','s'],mid:['سيولة مقبولة لهذا الحجم','n'],low:['سيولة ضعيفة لهذا الحجم','r']};
/* the largest usual holding: the capital written in the calculator and the limit for one stock */
function planSize(){const c=P.calc&&+P.calc.capital,l=(P.rk&&+P.rk.posMax)||25;return c>0?c*l/100:null;}
/* both ways: commission and slippage in percent of the trade, and as a share of the hoped-for gain */
function tradeCost(entry,target,fee,slip){if(!(entry>0))return null;const pct=2*((+fee||0)+(+slip||0)),gain=target>entry?(target/entry-1)*100:null;return{pct,gain,eats:gain?pct/gain*100:null};}
function liqBadge(r){const s=planSize(),l=liqOf(s,r&&r.dv);return l&&l.lvl==='low'?' <span class="tag safe-tag" title="'+esc(_t('صفقة بحجم')+' '+fmtMoney.format(s)+' '+_t('تساوي')+' '+(l.p*100).toFixed(0)+'% '+_t('من تداول يوم معتاد'))+'">'+esc(_t('سيولة ضعيفة'))+'</span>':'';}
function calcLiqHTML(value,entry,target,fee){
  let h='';const slip=((P.bt&&(P.bt[S.ex]||P.bt.OTHER))||{}).slip||0,c=tradeCost(entry,target,fee*100,slip);
  if(c)h+='<div><span>'+esc(_t('كلفة الشراء والبيع'))+'</span><b>'+NUM(c.pct.toFixed(2)+'%')+'</b></div>'+(c.eats!=null?'<div><span>'+esc(_t('تأخذ من الربح المتوقع'))+'</span><b style="color:'+(c.eats>25?'var(--sell)':'inherit')+'">'+NUM(c.eats.toFixed(0)+'%')+'</b></div>':'');
  const l=S.source==='live'&&!S.isFund&&['SR','CA','US'].includes(S.ex)?liqOf(value,dayValue(S.daily)):null;
  if(l)h+='<div style="grid-column:1/-1"><span>'+esc(_t('قيمة الصفقة من تداول يوم معتاد'))+'</span><b>'+liqPct(l.p)+'</b> <span class="kind '+LIQ_AR[l.lvl][1]+'">'+esc(_t(LIQ_AR[l.lvl][0]))+'</span>'+(l.lvl==='low'?' <span class="rk-warn">'+esc(_t('الأفضل تقسيمها على جلسات عددها'))+' '+NUM(l.days)+'</span>':'')+'</div>';
  return h;}

/* ---------- what the price did after the results ----------
   The sources give only the date of the last release, so the program writes each one down and the list grows with time. */
const EA_CLOSE={SR:12,CA:12.5,US:20};   /* the close in UTC hours; a release after it moves the next session */
function earnReact(D,rel,ex){
  const day=Math.floor(rel/DAY)*DAY,late=(rel-day)/36e5>=(EA_CLOSE[ex]||12),i=D.findIndex(d=>{const t=Math.floor(d.t/DAY)*DAY;return late?t>day:t>=day;});
  if(i<1||D[i].t-rel>8*DAY)return null;const c=D[i-1].c,at=k=>D[i+k]?(D[i+k].c/c-1)*100:null;
  const m=[];for(let k=Math.max(1,i-60);k<i;k++)m.push(Math.abs(D[k].c/D[k-1].c-1)*100);m.sort((a,b)=>a-b);
  return{t:D[i].t,i,d0:at(0),d5:at(5),d20:at(20),usual:m.length>=20?m[m.length>>1]:null};}
function earnMerge(list,rel){const l=(list||[]).slice();if(rel>0&&!l.some(t=>Math.abs(t-rel)<20*DAY))l.push(rel);return l.sort((a,b)=>b-a).slice(0,16);}
async function earnDates(ex,code,f){
  const all=await Store.get('earnLog',{}),k=ex+':'+code,rel=f&&f.earnings_release_date?f.earnings_release_date*1000:0,l=earnMerge(all[k],rel<Date.now()?rel:0);
  if(l.length&&JSON.stringify(l)!==JSON.stringify(all[k])){all[k]=l;await Store.set('earnLog',all);}
  return l;}
function earnHTML(D,dates,ex){
  const l=dates.map(t=>earnReact(D,t,ex)).filter(Boolean);if(!l.length)return null;const pc=v=>v==null?'<span class="muted">'+esc(_t('لم تكتمل'))+'</span>':chgSpan(v/100);
  return l.slice(0,6).map(x=>esc(fmtDate.format(x.t))+': '+esc(_t('الجلسة الأولى'))+' '+pc(x.d0)+(x.usual&&Math.abs(x.d0)>=3*x.usual?' <span class="tag">'+esc(_t('حركة كبيرة'))+'</span>':'')+' · '+esc(_t('بعد 5 جلسات'))+' '+pc(x.d5)+' · '+esc(_t('بعد 20 جلسة'))+' '+pc(x.d20)).join('<br>')
    +(l[0].usual?'<br><span class="muted">'+esc(_t('الحركة اليومية المعتادة'))+' '+NUM(l[0].usual.toFixed(1)+'%')+'</span>':'');}

/* ---------- the average price paid since an event (volume-weighted) ---------- */
function avwapFrom(D,i0){const out=new Array(D.length).fill(null);let pv=0,v=0;if(i0==null||!(i0>=0))return out;for(let i=i0;i<D.length;i++){const d=D[i],q=d.v||0;pv+=(d.h+d.l+d.c)/3*q;v+=q;out[i]=v>0?pv/v:null;}return out;}
/* the anchors: the lowest price of the last 250 sessions (at least ten sessions old), and the last results */
function avwapAnchors(D,rel,ex){const n=D.length;if(n<30)return{};let lo=Math.max(0,n-250);for(let i=lo;i<n-10;i++)if(D[i].l<D[lo].l)lo=i;const e=rel?earnReact(D,rel,ex):null;return{low:lo,earn:e&&n-e.i>=2?e.i:null};}
const AVW={key:'',rel:0};
function avwapLines(D){const a=avwapAnchors(D,AVW.key===S.ex+':'+S.code?AVW.rel:0,S.ex);
  return[a.low!=null?{a:avwapFrom(D,a.low),i:a.low,col:'#0f8f8f',ar:'متوسط المشترين منذ القاع'}:null,a.earn!=null?{a:avwapFrom(D,a.earn),i:a.earn,col:'#c2571a',ar:'متوسط المشترين منذ النتائج'}:null].filter(Boolean);}
function avwapHTML(D){
  const n=D.length-1,l=avwapLines(D).filter(x=>x.a[n]>0);if(!l.length)return null;
  return l.map(x=>esc(_t(x.ar))+' ('+esc(fmtDate.format(D[x.i].t))+'): '+NUM(fp(x.a[n]))+' · '+esc(_t(D[n].c>=x.a[n]?'السعر فوقه: المشترون منذ ذلك اليوم رابحون في المتوسط':'السعر تحته: المشترون منذ ذلك اليوم خاسرون في المتوسط'))).join('<br>');}

/* ---------- the rows added to the card of the analysis page ---------- */
async function insightRows(ex,code,f,li,na){
  const D=S.daily||[],out=[],b=await brLoad(ex).catch(()=>null),p=sectorPlace(b,code);
  const dates=await earnDates(ex,code,f);AVW.key=S.ex+':'+S.code;AVW.rel=dates[0]||0;
  out.push(li('تحسن الأساسيات',impHTML(f&&f.imp)||na(f&&f.sector==='Finance'?'لا تُطبَّق هذه الدرجة على البنوك والتأمين.':'لا توجد حسابات سنوية كافية.')));
  out.push(li('القطاع',p&&p.sec?esc(EN?p.sec.k:p.sec.ar)+': '+esc(_t('ترتيبه بين القطاعات'))+' '+NUM(p.pos+' / '+p.of)+' · '+esc(_t('مقابل السوق في 6 أشهر'))+' '+brPts(p.sec.r6)+'<br>'+esc(_t('ترتيب السهم داخل قطاعه'))+' '+NUM(p.rank+' / '+p.n):na('لا توجد بيانات قطاع كافية.')));
  const dv=dayValue(D),s=planSize(),l=liqOf(s,dv);
  out.push(li('السيولة',dv?esc(_t('تداول يوم معتاد'))+' '+NUM(fmtMoney.format(Math.round(dv)))+(l?'<br>'+esc(_t('صفقة بحجم'))+' '+NUM(fmtMoney.format(s))+': '+liqPct(l.p)+' <span class="kind '+LIQ_AR[l.lvl][1]+'">'+esc(_t(LIQ_AR[l.lvl][0]))+'</span>'+(l.lvl==='low'?' · '+esc(_t('الأفضل تقسيمها على جلسات عددها'))+' '+NUM(l.days):''):''):na('لا توجد أحجام تداول كافية.')));
  out.push(li('بعد إعلان النتائج',earnHTML(D,dates,ex)||na('لا يوجد تاريخ إعلان لهذه الشركة ضمن المدة المعروضة.')));
  const a=avwapHTML(D);if(a)out.push(li('متوسط سعر المشترين',a));
  return out;}
