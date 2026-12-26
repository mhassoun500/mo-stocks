/* ================= relative strength, safety, Sharia changes, expected dividends, compound alerts (2.24)
                     and rebalancing, correlation, foreign ownership (2.25) ================= */

/* ---------- relative strength: a year's change without the last month, ranked inside its own market ----------
   Tested on 24 December 2026 (tools/verdict): in the Saudi market the strongest fifth did better than the market average over
   the next 20 and 60 sessions; in Egypt and the US the difference was within chance. So it enters the order of the
   opportunities in the Saudi market only, and is information elsewhere. */
function yearMom(D){const n=D.length;if(n<230)return null;const a=D[Math.max(0,n-251)].c,b=D[n-21].c;return a>0&&b>0?b/a-1:null;}
function rsRank(rows){
  const l=rows.filter(r=>r&&r.m12!=null&&isFinite(r.m12)).sort((a,b)=>a.m12-b.m12),n=l.length;
  for(const r of rows)r.rs=null;
  if(n>=20)l.forEach((r,i)=>{r.rs=Math.round(i/(n-1)*100);});
  return n;}
/* the order of the opportunities: quality, and in the Saudi market half quality and half relative strength */
const oppScore=(r,ex)=>ex==='SR'&&r.rs!=null?((r.q||0)+r.rs)/2:(r.q||0);
/* the ranks of the last full scan of each market are kept, so the analysis page and the alerts can use them */
const RS={m:{}};
async function rsSave(ex,rows){const m={};for(const r of rows)if(r.rs!=null)m[r.code]=r.rs;if(Object.keys(m).length<100)return;RS.m[ex]={at:Date.now(),m};await Store.set('rsMap',RS.m);}
async function rsLoad(){RS.m=await Store.get('rsMap',{});}
const rsOf=(ex,code)=>{const x=RS.m[ex];return x&&Date.now()-x.at<14*DAY&&x.m[code]!=null?x.m[code]:null;};

/* the volume of the last finished session against the twenty before it */
function volRatio(D){const n=D.length;if(n<22)return null;let s=0;for(let i=n-21;i<n-1;i++)s+=D[i].v||0;return s>0&&D[n-1].v>0?D[n-1].v/(s/20):null;}

/* ---------- financial safety: plain warnings from the published figures ----------
   Banks and insurers are judged by other measures, so only their profit is read. Fewer than three figures: not judged. */
function safetyChecks(f){
  if(!f)return null;const fin=f.sector==='Finance',num=k=>typeof f[k]==='number'&&isFinite(f[k])?f[k]:null,out=[];
  const add=(k,v,bad,text,val)=>{if(v!=null)out.push({k,bad:!!bad,text,val});};
  const ni=num('net_income_ttm'),ocf=num('cash_f_operating_activities_ttm');
  add('ni',ni,ni<0,'الشركة خاسرة في آخر 12 شهرًا','');
  if(!fin){
    const z=num('altman_z_score_ttm'),cr=num('current_ratio_fq'),de=num('debt_to_equity_fq'),nd=num('net_debt_to_ebitda_fq'),ic=num('interst_cover_ttm');
    add('z',z,z<1.8,'مؤشر ألتمان لخطر التعثر في منطقة الخطر (أقل من 1.8)',z!=null?z.toFixed(1):'');
    add('cr',cr,cr<1,'الالتزامات قصيرة الأجل أكبر من الأصول المتداولة',cr!=null?cr.toFixed(2):'');
    add('de',de,de>2||de<0,'الديون أكثر من ضعف حقوق المساهمين',de!=null?de.toFixed(1):'');
    add('nd',nd,nd>4,'صافي الدين أكثر من 4 أضعاف الربح التشغيلي قبل الإهلاك',nd!=null?nd.toFixed(1):'');
    add('ic',ic,ic<1.5,'الربح التشغيلي يغطي الفوائد بالكاد أو لا يغطيها',ic!=null?ic.toFixed(1):'');
    add('ocf',ocf,ocf<0,ni>0?'ربح معلن من دون نقد: التدفق النقدي التشغيلي سالب':'التدفق النقدي التشغيلي سالب','');}
  const warn=out.filter(x=>x.bad);
  return{n:out.length,warn,fin,judged:fin?ni!=null:out.length>=3};}
const safeCount=f=>{const s=safetyChecks(f);return s&&s.judged&&!s.fin?s.warn.length:s&&s.fin&&s.warn.length?s.warn.length:null;};
function safeBadge(n,list){return n?' <span class="tag safe-tag" title="'+esc((list||[]).map(x=>_t(x.text)).join(' · ')||_t('تحذيرات السلامة المالية'))+'">⚠ '+NUM(n)+'</span>':'';}

/* ---------- compound alerts: several conditions together on every asset of the watchlist ---------- */
const MULTI_EXTRA=['foP','foCh'];
function multiRow(it,r){
  const A=r.A,D=r.Dc||r.D,x=typeof scanExtras==='function'?scanExtras(r.D,computeInd(r.D),A):{},f=r.extra||null,p=typeof purifyInfo==='function'?purifyInfo(it.code,it.ex):null,fo=foOf(it.ex,it.code);
  return Object.assign({},x,{stance:A.stance,conf:r.conf,rsi:A.rsi,chgP:r.chg!=null?r.chg*100:null,distBuyP:A.buy?(A.buy.hi-A.close)/A.close*100:null,
    fairDisc:r.fair>0?(r.fair-A.close)/r.fair*100:null,purN:p?p.val:null,vr:volRatio(D),rs:rsOf(it.ex,it.code),safeN:safeCount(f),imp:f&&f.imp?f.imp.s:null,dvM:(v=>v?v/1e6:null)(dayValue(D)),foP:fo?fo.own:null,foCh:fo?fo.week:null});}
function multiOk(m,row,sh){
  if(!m||!m.on||(!m.stance&&!m.sharia&&!(m.rules||[]).length))return false;
  if(m.stance&&row.stance!==m.stance)return false;
  if(m.sharia&&sh!=='ok')return false;
  return scanPass(row,m.rules);}
function multiFlags(it,r,nm){
  const l=((typeof P!=='undefined'&&P.multi)||[]).filter(m=>m&&m.on);if(!l.length)return[];
  const row=multiRow(it,r),i=shariaInfo(it.code,it.ex),sh=i?i.s:'';
  return l.filter(m=>multiOk(m,row,sh)).map(m=>Object.assign({g:'multi',k:'multi-'+m.id},AM(nm,': ',AW(_t('تحققت شروط تنبيهك')),' «'+m.name+'» (',AW(_t('السعر')),' '+fp(r.A.close)+')')));}

/* ---------- a change of the Sharia verdict of a stock you hold or watch ----------
   Compared only when the same source gives both verdicts; a list that is missing for a while says nothing. */
const shSrc=i=>String(i.head||i.src||'').split('·')[0].trim();
function shChanges(seen,assets,info,now){
  const next=Object.assign({},seen),out=[];
  for(const a of assets){const i=info(a.code,a.ex);if(!i||!i.s)continue;const k=a.ex+':'+a.code,old=seen[k],src=shSrc(i);
    if(old&&old.src===src&&old.s!==i.s)out.push(Object.assign({from:old.s,to:i.s,src},a));
    if(!old||old.s!==i.s||old.src!==src)next[k]={s:i.s,src,at:now};}
  return{next,out};}
/* compliant companies of the same line of business: the same industry first, then the same sector, the largest first */
function shAlternatives(ex,code,d,names,info,n){
  const f=d&&d.f,me=f&&f[code];if(!me||!me.sector)return[];
  return Object.keys(f).filter(c=>c!==code&&f[c].sector===me.sector).map(c=>({code:c,same:!!me.industry&&f[c].industry===me.industry,cap:f[c].market_cap_basic||0,i:info(c,ex)}))
    .filter(x=>x.i&&x.i.s==='ok').sort((a,b)=>(b.same-a.same)||b.cap-a.cap).slice(0,n||4).map(x=>({code:x.code,same:x.same,name:(names&&names[x.code])||x.code}));}
const ALT={};
async function altFor(ex,code){
  const size=ex==='US'?'500':'',q=size?{ex,size}:{ex};
  if(!ALT[ex]||Date.now()-ALT[ex].at>12*36e5){const [d,u]=await Promise.all([api('/api/scanfund',q).catch(()=>null),api('/api/universe',q).catch(()=>null)]);
    if(!d||!d.ok)return[];const nm={};for(const it of(u&&u.items)||[])nm[it.symbol.replace(/\.(SR|CA)$/,'')]=EN?(it.nameEn||it.name):(it.short||it.name);ALT[ex]={at:Date.now(),d,nm};}
  let d=ALT[ex].d;
  if(!d.f[code]){const e=await api('/api/extra',{ex,codes:code}).catch(()=>null);if(e&&e.ok&&e.f[code])d=Object.assign({},d,{f:Object.assign({},d.f,{[code]:e.f[code]})});}
  return shAlternatives(ex,code,d,ALT[ex].nm,shariaInfo,4);}
const SHW={at:0,busy:false};
async function shWatch(force){
  if(!LOCAL||SHW.busy||(!force&&Date.now()-SHW.at<6*36e5))return;SHW.busy=true;SHW.at=Date.now();
  try{
    const trades=(await Store.get('journal',[])).filter(t=>t&&!t.exit),as=new Map();
    for(const it of W.items)if(!(it.off||[]).includes('sh'))as.set(it.ex+':'+it.code,{ex:it.ex,code:it.code,name:it.short||it.code});
    for(const t of trades)as.set(t.ex+':'+t.code,{ex:t.ex,code:t.code,name:t.name||t.code,held:true});
    const l=[...as.values()].filter(a=>['SR','CA','US'].includes(a.ex));if(!l.length)return;
    const {next,out}=shChanges(await Store.get('shariaSeen',{}),l,shariaInfo,Date.now());await Store.set('shariaSeen',next);
    if(!out.length)return;const log=await Store.get('alertLog',[]),text=[];
    for(const c of out){const alt=c.to!=='ok'?await altFor(c.ex,c.code).catch(()=>[]):[];
      const m=AM(c.name,': ',AW(_t('تغيّر الحكم الشرعي من')),' «',AW(_t(SH_WORD[c.from]||c.from)),'» ',AW(_t('إلى')),' «',AW(_t(SH_WORD[c.to]||c.to)),'» ('+c.src+')',...(alt.length?[' · ',AW(_t('بدائل متوافقة')),': '+alt.map(a=>a.name).join('، ')]:[]));
      log.unshift({t:Date.now(),msg:m.msg,parts:m.parts});text.push(m.msg);}
    await Store.set('alertLog',log.slice(0,150));renderAlertLog();
    if(P.alerts.enabled){apiPost('/api/notify',{title:_t('تغيّر الحكم الشرعي'),body:text.slice(0,3).join('\n'),desktop:P.alerts.desktop,telegram:P.alerts.telegram,text:'☪ '+_t('تغيّر الحكم الشرعي')+'\n\n'+text.map(x=>'• '+x).join('\n')}).catch(()=>{});toast(text[0],9000);}
  }finally{SHW.busy=false;}
}

/* ---------- foreign ownership (Saudi market) ---------- */
const FO={d:null,at:0};
async function foLoad(){if(!LOCAL)return null;if(FO.d&&FO.d.ok&&Date.now()-FO.at<36e5)return FO.d;
  FO.at=Date.now();const j=await api('/api/foreign').catch(()=>null);if(j&&j.ok)FO.d=j;return FO.d||j;}
const foOf=(ex,code)=>ex==='SR'&&FO.d&&FO.d.ok&&FO.d.rows[code]||null;
const foPts=v=>'<span class="chg '+(v>0?'up':v<0?'dn':'')+'">'+NUM((v>0?'+':'')+v.toFixed(2))+'</span>';
const foSource=d=>esc(_t('المصدر'))+': <a href="'+esc(d.url)+'" data-url="'+esc(d.url)+'">'+esc(_t(d.source))+'</a> · '+esc(_t('جلسة'))+' '+esc(fmtDate.format(Date.parse(d.date)));
function foTop(d,n){const l=Object.entries(d.rows).map(([code,r])=>Object.assign({code},r)).filter(r=>r.day);
  return{up:l.filter(r=>r.day>0).sort((a,b)=>b.day-a.day).slice(0,n),dn:l.filter(r=>r.day<0).sort((a,b)=>a.day-b.day).slice(0,n)};}
async function renderForeign(){
  const box=$('#foBox');if(!box)return;const d=await foLoad();
  if(!d||!d.ok){box.innerHTML='<p class="empty">'+esc(_t((d&&d.error)||'لم تصل بيانات ملكية الأجانب بعد.'))+'</p>';return;}
  const t=foTop(d,8),tb=(l,h)=>'<div><h3 class="sub-h">'+esc(_t(h))+'</h3><div class="tbl-wrap"><table><thead><tr><th>'+esc(_t('السهم'))+'</th><th>'+esc(_t('الملكية الآن'))+'</th><th>'+esc(_t('تغير اليوم (نقطة)'))+'</th><th>'+esc(_t('آخر الأيام المقروءة'))+'</th></tr></thead><tbody>'
    +(l.map(r=>'<tr><td><a href="#" data-open="SR:'+esc(r.code)+'">'+esc(r.n)+'</a> <span class="small muted num">'+esc(r.code)+'</span></td><td>'+NUM(r.own.toFixed(2)+'%')+'</td><td>'+foPts(r.day)+'</td><td>'+foPts(r.week)+'</td></tr>').join('')||'<tr><td colspan="4" class="empty">—</td></tr>')+'</tbody></table></div></div>';
  box.innerHTML='<div class="grid-2 even">'+tb(t.up,'أكبر زيادة')+tb(t.dn,'أكبر نقص')+'</div><p class="small muted">'+foSource(d)+' · '+esc(_t('عدد الأيام المقروءة'))+': '+NUM(d.days)+'</p>';}

/* ---------- the card of the analysis page ---------- */
async function loadPlus(seq){
  const card=$('#plusCard');if(!card)return;
  if(!LOCAL||S.source!=='live'||S.isFund||!['SR','CA','US'].includes(S.ex)){card.hidden=true;return;}
  const ex=S.ex,code=purCode(S.code);card.hidden=false;$('#plusBody').innerHTML='<p class="small muted">'+esc(_t('جارٍ التحميل…'))+'</p>';
  const [e,fo]=await Promise.all([api('/api/extra',{ex,codes:code}).catch(()=>null),ex==='SR'?foLoad():null]);if(seq!==S.loadSeq)return;
  const f=e&&e.ok&&(e.f[code]||e.f[code.replace('-','.')])||null,s=safetyChecks(f),rs=rsOf(ex,code),i=shariaInfo(S.code,ex),part=[];
  const li=(h,b)=>'<li class="plain"><b>'+esc(_t(h))+'</b><div class="small">'+b+'</div></li>',na=t=>'<span class="muted">'+esc(_t(t))+'</span>';
  part.push(li('قوة السهم مقابل سوقه',rs!=null?NUM(rs+'/100')+' · '+esc(_t(rs>=80?'من أقوى خُمس في سوقه خلال السنة':rs<=20?'من أضعف خُمس في سوقه خلال السنة':'في وسط سوقه خلال السنة'))+(ex==='SR'?'':' <span class="muted">('+esc(_t('للعرض فقط: لم يثبت أثرها في هذا السوق'))+')</span>'):na('تظهر بعد أول فحص كامل لهذا السوق.')));
  part.push(...await insightRows(ex,code,f,li,na));if(seq!==S.loadSeq)return;
  part.push(li('السلامة المالية',!s||!s.judged?na('لا توجد أرقام كافية للحكم.'):s.warn.length?s.warn.map(x=>'⚠ '+esc(_t(x.text))+(x.val?' ('+NUM(x.val)+')':'')).join('<br>'):'<span class="kind s">'+esc(_t(s.fin?'لا خسارة في آخر 12 شهرًا':'لا تحذيرات'))+'</span> <span class="muted">'+(s.fin?esc(_t('البنوك والتأمين تُقاس بمعايير أخرى، فلا تُطبَّق عليها بقية الاختبارات.')):esc(_t('عدد الاختبارات'))+': '+NUM(s.n))+'</span>'));
  if(S.show.avw)draw();
  if(ex==='SR'){const r=foOf(ex,code);part.push(li('ملكية الأجانب',r?NUM(r.own.toFixed(2)+'%')+' · '+esc(_t('تغير اليوم (نقطة)'))+' '+foPts(r.day)+' · '+esc(_t('آخر الأيام المقروءة'))+' '+foPts(r.week)+'<br><span class="muted">'+foSource(fo)+'</span>':na(fo&&fo.ok?'لم تتغير ملكية الأجانب في هذا السهم في الأيام المقروءة.':'لم تصل بيانات ملكية الأجانب بعد.')));}
  $('#plusBody').innerHTML='<ul class="list">'+part.join('')+'<li class="plain" id="altRow" hidden></li></ul>';
  if(i&&i.s!=='ok'){const alt=await altFor(ex,code).catch(()=>[]);if(seq!==S.loadSeq)return;const row=$('#altRow');
    if(row){row.hidden=false;row.innerHTML='<b>'+esc(_t('بدائل متوافقة شرعيًا'))+'</b><div class="small">'+(alt.length?alt.map(a=>'<a href="#" data-open="'+esc(ex)+':'+esc(a.code)+'">'+esc(a.name)+'</a>'+(a.same?'':' <span class="muted">('+esc(_t('القطاع نفسه'))+')</span>')).join(' · ')+'<br><span class="muted">'+esc(_t('الأقرب نشاطًا ثم الأكبر حجمًا، وليست توصية.'))+'</span>':na('لا توجد شركة متوافقة في القطاع نفسه ضمن القوائم.'))+'</div>';}}
}

/* ---------- expected dividends of the next 12 months ----------
   What was paid in the last 12 months is taken to repeat on the same dates; an announced one replaces its estimate. */
function divForecast(divs,x,now,held){
  const out=[],D=DAY,list=(divs||[]).filter(d=>d[1]>0&&d[0]<=now).sort((a,b)=>a[0]-b[0]),sec=k=>x&&x[k]?x[k]*1000:null;
  for(const [t,a] of list)if(t>now-365*D){const reg=list.some(d=>Math.abs(d[0]-(t-365*D))<=75*D);out.push({t:t+365*D,amt:a,kind:reg?'repeat':'once'});}
  const up=sec('dividend_ex_date_upcoming'),upPay=sec('dividend_payment_date_upcoming'),upA=x&&x.dividend_amount_upcoming;
  if(up&&upA>0&&up>=now-D){for(let i=out.length-1;i>=0;i--)if(Math.abs(out[i].t-up)<=60*D)out.splice(i,1);out.push({t:upPay||up,ex:up,amt:upA,kind:'announced'});}
  const re=sec('dividend_ex_date_recent'),rp=sec('dividend_payment_date_recent'),ra=x&&x.dividend_amount_recent;
  if(rp&&rp>now&&re<=now&&ra>0&&!(held>re))out.push({t:rp,ex:re,amt:ra,kind:'due'});
  return out.filter(e=>e.t>now-D&&e.t<=now+366*D).sort((a,b)=>a.t-b.t);}
function divSummary(items){   /* items: {cur,name,qty,value,cost,list} -> one summary per currency, by month */
  const by={};
  for(const p of items){const c=by[p.cur]=by[p.cur]||{cur:p.cur,total:0,sure:0,value:0,cost:0,months:{},rows:[]};c.value+=p.value||0;c.cost+=p.cost||0;
    for(const e of p.list){const v=e.amt*p.qty,m=new Date(e.t).toISOString().slice(0,7);c.total+=v;if(e.kind==='announced'||e.kind==='due')c.sure+=v;c.months[m]=(c.months[m]||0)+v;c.rows.push({t:e.t,name:p.name,ex:p.ex,code:p.code,per:e.amt,sum:v,kind:e.kind});}}
  return Object.values(by).map(c=>{c.rows.sort((a,b)=>a.t-b.t);return c;});}
const DV={busy:false};
const DV_KIND={announced:['معلن','s'],due:['مستحق لك','s'],repeat:['متكرر سنويًا','n'],once:['دُفع مرة، قد لا يتكرر','']};
async function runDividends(){
  if(DV.busy)return;DV.busy=true;$('#dvGo').disabled=true;const box=$('#dvOut');box.innerHTML='<p class="small muted">'+esc(_t('جارٍ جلب التوزيعات…'))+'</p>';
  try{
    if(!J.loaded)await loadJournal();const pos={};
    for(const t of J.trades.filter(t=>!t.exit&&t.qty>0&&['SR','CA','US'].includes(t.ex))){const k=t.ex+':'+t.code,p=pos[k]=pos[k]||{ex:t.ex,code:t.code,name:t.name||t.code,cur:curOf(t),qty:0,value:0,cost:0,lots:[]};
      p.qty+=t.qty;p.value+=(t.last>0?t.last:t.entry)*t.qty;p.cost+=t.entry*t.qty;p.lots.push(t);}
    const l=Object.values(pos);if(!l.length){box.innerHTML='<p class="empty">'+esc(_t('لا توجد صفقات مفتوحة على أسهم.'))+'</p>';return;}
    const X={},bad=[];for(const ex of ['SR','CA','US']){const c=l.filter(p=>p.ex===ex).map(p=>p.code);if(c.length){const j=await api('/api/extra',{ex,codes:c.join(',')}).catch(()=>null);X[ex]=j&&j.f||{};}}
    await Promise.all(l.map(async p=>{const j=await api('/api/history',{code:p.code,ex:p.ex,range:'5y'}).catch(()=>null);
      if(!j||!j.ok){bad.push(p.name);p.list=[];return;}
      const x=(X[p.ex]||{})[p.code.replace('-','.')],now=Date.now(),re=x&&x.dividend_ex_date_recent*1000;
      p.list=divForecast(j.dividends,x,now);const due=p.list.find(e=>e.kind==='due');   /* only the shares held before the ex-date are owed it */
      if(due){const q=p.lots.filter(t=>t.date<re).reduce((s,t)=>s+t.qty,0);if(q)due.amt=due.amt*q/p.qty;else p.list=p.list.filter(e=>e!==due);}}));
    await Store.set('divFc',{at:Date.now(),pf:J.pf||'',sum:divSummary(l),bad});await renderDividends();
  }finally{DV.busy=false;$('#dvGo').disabled=false;}
}
async function renderDividends(){
  const box=$('#dvOut');if(!box||DV.busy&&box.querySelector('table'))return;const d=await Store.get('divFc',null);if(!d){box.innerHTML='<p class="small muted">'+esc(_t('اضغط «احسب» لعرض ما يُتوقع وصوله من صفقاتك المفتوحة.'))+'</p>';return;}
  const mon=new Intl.DateTimeFormat(EN?'en-GB':'ar-EG-u-nu-latn',{month:'short',year:'2-digit'}),money=v=>NUM(fmtMoney.format(v));
  box.innerHTML=d.sum.map(c=>{const mx=Math.max(...Object.values(c.months),1),cur=esc(purCurLabel(c.cur));
    return '<div class="dv-cur"><div class="kpis"><div class="metric"><span class="k">'+esc(_t('المتوقع خلال 12 شهرًا'))+'</span><span class="v">'+money(c.total)+' '+cur+'</span><span class="s">'+esc(_t('منه معلن'))+' '+money(c.sure)+'</span></div>'
      +'<div class="metric"><span class="k">'+esc(_t('العائد على القيمة الحالية'))+'</span><span class="v">'+(c.value?NUM((c.total/c.value*100).toFixed(1)+'%'):'—')+'</span><span class="s">'+esc(_t('على التكلفة'))+' '+(c.cost?NUM((c.total/c.cost*100).toFixed(1)+'%'):'—')+'</span></div></div>'
      +(c.rows.length?'<div class="dv-months">'+Object.keys(c.months).sort().map(m=>'<div class="rk-row"><span>'+esc(mon.format(Date.parse(m+'-15')))+'</span>'+rkBar(c.months[m]/mx*100,false)+'<b>'+money(c.months[m])+'</b></div>').join('')+'</div>'
        +'<details><summary class="small">'+esc(_t('التفاصيل'))+' ('+NUM(c.rows.length)+')</summary><div class="tbl-wrap"><table><thead><tr><th>'+esc(_t('التاريخ'))+'</th><th>'+esc(_t('السهم'))+'</th><th>'+esc(_t('للسهم الواحد'))+'</th><th>'+esc(_t('المبلغ'))+'</th><th>'+esc(_t('الحالة'))+'</th></tr></thead><tbody>'
        +c.rows.map(r=>'<tr><td>'+esc(fmtDate.format(r.t))+'</td><td>'+esc(r.name)+'</td><td>'+NUM(+r.per.toFixed(4))+'</td><td>'+money(r.sum)+'</td><td><span class="kind '+DV_KIND[r.kind][1]+'">'+esc(_t(DV_KIND[r.kind][0]))+'</span></td></tr>').join('')+'</tbody></table></div></details>'
        :'<p class="small muted">'+esc(_t('لا توزيعات في آخر 12 شهرًا لأسهمك بهذه العملة.'))+'</p>')+'</div>';}).join('')
    +'<p class="small muted">'+esc(_t('آخر حساب'))+': '+esc(fmtLocalTime.format(d.at))+(d.bad&&d.bad.length?' · <span class="rk-warn">'+esc(_t('لم تصل توزيعات'))+': '+esc(d.bad.join('، '))+'</span>':'')+'</p>';}

/* ---------- rebalancing: the shares you want against the shares you have, in each market ---------- */
function rbHoldings(sum){const by={};for(const p of sum.positions){const x=by[p.code]=by[p.code]||{code:p.code,name:p.name,qty:0,value:0};x.qty+=p.qty;x.value+=p.value;}
  return Object.values(by).map(x=>Object.assign(x,{price:x.value/x.qty,share:sum.equity>0?x.value/sum.equity*100:0})).sort((a,b)=>b.value-a.value);}
function rbPlan(sum,tg){
  const rows=rbHoldings(sum).map(h=>{const t=tg[h.code],has=t!=null&&t!==''&&isFinite(t)&&+t>=0,diff=has?sum.equity*t/100-h.value:null;
    return Object.assign(h,{target:has?+t:null,diff,n:diff==null?null:Math.max(-h.qty,Math.trunc(diff/h.price))});});
  const set=rows.filter(r=>r.target!=null),buy=set.reduce((s,r)=>s+Math.max(0,r.n)*r.price,0),sell=set.reduce((s,r)=>s+Math.max(0,-r.n)*r.price,0);
  return{rows,total:rows.reduce((s,r)=>s+(r.target!=null?r.target:r.share),0),buy,sell,cash:sum.cash+sell-buy};}
function rbSuggest(sum,kind,max){const h=rbHoldings(sum),o={};
  for(const x of h)o[x.code]=kind==='equal'?+(sum.value/sum.equity*100/h.length).toFixed(1):+Math.min(x.share,max).toFixed(1);return o;}
const rbKey=(ex,code)=>rkCashKey(ex)+'|'+code;
function rbTargets(ex){const t=(P.rk&&P.rk.tgt)||{},pre=rkCashKey(ex)+'|',o={};for(const k in t)if(k.startsWith(pre)&&t[k]!=null)o[k.slice(pre.length)]=t[k];return o;}
function rbSet(ex,obj){const t=Object.assign({},P.rk&&P.rk.tgt);for(const c in obj)t[rbKey(ex,c)]=obj[c]===''?null:obj[c];setPref('rk.tgt',t);}
function renderRebalance(){
  const box=$('#rbBox');if(!box)return;const sums=rkSummaries().filter(s=>s.equity>0);const open=new Set($$('#rbBox details[open]').map(d=>d.dataset.rb));
  box.innerHTML=sums.map(s=>{const p=rbPlan(s,rbTargets(s.ex)),any=p.rows.some(r=>r.target!=null),m=v=>NUM(fmtMoney.format(v));
    return '<details data-rb="'+esc(s.ex)+'"'+(open.has(s.ex)?' open':'')+'><summary>'+esc(_t('إعادة التوازن'))+' — '+esc(_t(RK_MK[s.ex]?RK_MK[s.ex][0]:s.ex))+'</summary><div class="actions"><button class="btn xs" type="button" data-rbs="equal" data-ex="'+esc(s.ex)+'">'+esc(_t('حصص متساوية'))+'</button> <button class="btn xs" type="button" data-rbs="cap" data-ex="'+esc(s.ex)+'">'+esc(_t('قلّص ما زاد عن الحد'))+'</button> <button class="btn xs ghost" type="button" data-rbs="clear" data-ex="'+esc(s.ex)+'">'+esc(_t('مسح'))+'</button></div>'
      +'<div class="tbl-wrap"><table><thead><tr><th>'+esc(_t('السهم'))+'</th><th>'+esc(_t('حصته الآن'))+'</th><th>'+esc(_t('الحصة المستهدفة %'))+'</th><th>'+esc(_t('الفرق'))+'</th><th>'+esc(_t('عدد الأسهم'))+'</th></tr></thead><tbody>'
      +p.rows.map(r=>'<tr><td>'+esc(r.name)+'</td><td>'+NUM(r.share.toFixed(1)+'%')+'</td><td><input class="rb-in" type="number" min="0" max="100" step="0.5" data-rbt="'+esc(r.code)+'" data-ex="'+esc(s.ex)+'" value="'+(r.target!=null?r.target:'')+'" aria-label="'+esc(_t('الحصة المستهدفة %'))+' '+esc(r.name)+'"></td><td>'+(r.diff==null?'—':m(r.diff))+'</td><td>'+(r.n==null?'—':r.n===0?NUM(0):'<b style="color:var('+(r.n>0?'--up':'--down')+')">'+esc(_t(r.n>0?'شراء':'بيع'))+' '+NUM(Math.abs(r.n))+'</b>')+'</td></tr>').join('')+'</tbody></table></div>'
      +(any?'<p class="small">'+esc(_t('مجموع الحصص'))+' '+NUM(p.total.toFixed(1)+'%')+' · '+esc(_t('شراء'))+' '+m(p.buy)+' · '+esc(_t('بيع'))+' '+m(p.sell)+' · '+esc(_t('النقد بعدها'))+' '+m(p.cash)+(p.cash<-0.5||p.total>100.05?' <span class="rk-warn">⚠ '+esc(_t('النقد لا يكفي لهذه الحصص.'))+'</span>':'')+'</p>':'')+'</details>';}).join('')
    +(sums.length?'<p class="small muted">'+esc(_t('حساب للأعداد فقط، قبل العمولات والتطهير. لا يرسل البرنامج أي أمر للوسيط.'))+'</p>':'');}

/* ---------- correlation: do the holdings move together? ---------- */
function corrOf(a,b){const x=[],y=[];for(let i=1;i<a.length;i++)if(a[i]>0&&a[i-1]>0&&b[i]>0&&b[i-1]>0){x.push(a[i]/a[i-1]-1);y.push(b[i]/b[i-1]-1);}
  const n=x.length;if(n<60)return null;const m=l=>l.reduce((s,v)=>s+v,0)/n,mx=m(x),my=m(y);let c=0,vx=0,vy=0;for(let i=0;i<n;i++){c+=(x[i]-mx)*(y[i]-my);vx+=(x[i]-mx)**2;vy+=(y[i]-my)**2;}
  return vx&&vy?c/Math.sqrt(vx*vy):null;}
/* items: {name,value,px:[closes on common days]}; bets: how many unrelated holdings of equal size would spread the risk as well */
function corrSummary(items){
  const n=items.length,tot=items.reduce((s,x)=>s+x.value,0),M=items.map((a,i)=>items.map((b,j)=>i===j?1:j<i?null:corrOf(a.px,b.px)));for(let i=0;i<n;i++)for(let j=0;j<i;j++)M[i][j]=M[j][i];
  const pairs=[];let q=0,ok=true;for(let i=0;i<n;i++)for(let j=0;j<n;j++){if(M[i][j]==null){ok=false;continue;}q+=items[i].value*items[j].value/tot/tot*M[i][j];if(j>i)pairs.push({a:items[i].name,b:items[j].name,c:M[i][j]});}
  pairs.sort((a,b)=>b.c-a.c);return{M,pairs,avg:pairs.length?pairs.reduce((s,p)=>s+p.c,0)/pairs.length:null,bets:ok&&q>0?Math.min(n,1/q):null,n};}
async function runCorrelation(){
  const box=$('#crOut'),b=$('#crGo');if(b.disabled)return;b.disabled=true;box.innerHTML='<p class="small muted">'+esc(_t('جارٍ جلب الأسعار…'))+'</p>';
  try{const out=[];
    for(const s of rkSummaries()){const h=rbHoldings(s).slice(0,15);if(h.length<2)continue;const got=[];
      await Promise.all(h.map(async x=>{const j=await api('/api/history',{code:x.code,ex:s.ex,range:'1y'}).catch(()=>null);if(j&&j.ok)got.push(Object.assign({rows:j.rows},x));}));
      if(got.length<2)continue;got.sort((a,c)=>c.value-a.value);const days=[...new Set(got.flatMap(x=>x.rows.map(r=>dayKey(r[0]))))].sort().slice(-250);
      for(const x of got){const m=new Map(x.rows.map(r=>[dayKey(r[0]),r[4]]));x.px=days.map(d=>m.get(d)||null);}
      const c=corrSummary(got),hi=c.pairs.filter(p=>p.c>=0.6).slice(0,8);
      out.push('<h4>'+esc(_t(RK_MK[s.ex]?RK_MK[s.ex][0]:s.ex))+'</h4><p>'+esc(_t('أسهمك'))+': '+NUM(c.n)+(c.bets!=null?' · '+esc(_t('تعادل في توزيع المخاطرة نحو'))+' <b>'+NUM(c.bets.toFixed(1))+'</b> '+esc(_t('سهم مستقل')):'')+(c.avg!=null?' · '+esc(_t('متوسط الترابط'))+' '+NUM(c.avg.toFixed(2)):'')+'</p>'
        +(hi.length?'<ul class="list">'+hi.map(p=>'<li class="plain">⚠ <b>'+esc(p.a)+'</b> '+esc(_t('و'))+' <b>'+esc(p.b)+'</b>: '+NUM(p.c.toFixed(2))+' '+esc(_t('يتحركان معًا غالبًا'))+'</li>').join('')+'</ul>':'<p class="small muted">'+esc(_t('لا يوجد سهمان شديدا الترابط (0.60 فأكثر).'))+'</p>'));}
    box.innerHTML=out.join('')||'<p class="empty">'+esc(_t('يلزم سهمان مفتوحان على الأقل في سوق واحد.'))+'</p>';
  }finally{b.disabled=false;}
}

/* ---------- compound alerts in the watchlist page ---------- */
const MULTI_STANCE=[['','أي حكم'],['buy','منطقة شراء'],['sell','منطقة بيع'],['neutral','انتظار']];
const multiFields=()=>SCAN_FIELDS;
function renderMulti(){
  const box=$('#multiList');if(!box)return;const l=P.multi||[];
  box.innerHTML=l.map((m,i)=>'<div class="multi" data-mi="'+i+'"><div class="actions"><label class="field row"><input type="checkbox" data-mk="on"'+(m.on?' checked':'')+'><span>'+esc(_t('مفعّل'))+'</span></label><input type="text" maxlength="40" data-mk="name" value="'+esc(m.name)+'" aria-label="'+esc(_t('اسم التنبيه'))+'">'
      +'<select data-mk="stance" aria-label="'+esc(_t('الحكم'))+'">'+MULTI_STANCE.map(([k,t])=>'<option value="'+k+'"'+(k===(m.stance||'')?' selected':'')+'>'+esc(_t(t))+'</option>').join('')+'</select><label class="field row"><input type="checkbox" data-mk="sharia"'+(m.sharia?' checked':'')+'><span>'+esc(_t('متوافق شرعيًا'))+'</span></label>'
      +'<button class="btn xs" type="button" data-madd>'+esc(_t('أضف شرطًا'))+'</button> <button class="btn xs ghost" type="button" data-mdel>'+esc(_t('حذف التنبيه'))+'</button></div>'+(m.rules||[]).map(scanRuleRowHTML).join('')+'</div>').join('')||'<p class="small muted">'+esc(_t('لا توجد تنبيهات مركبة بعد.'))+'</p>';}
function multiSave(l){setPref('multi',l);renderMulti();}
function setupMulti(){
  const box=$('#multiList');if(!box)return;renderMulti();const cp=()=>JSON.parse(JSON.stringify(P.multi||[]));
  $('#multiAdd').addEventListener('click',()=>{const l=cp();if(l.length>=10){toast(_t('الحد عشرة تنبيهات مركبة.'));return;}
    l.push({id:Date.now().toString(36),on:true,name:_t('شراء بحجم مرتفع'),stance:'buy',sharia:true,rules:[{f:'vr',op:'ge',a:1.5,b:null}]});multiSave(l);});
  box.addEventListener('click',e=>{const w=e.target.closest('[data-mi]');if(!w)return;const l=cp(),m=l[+w.dataset.mi],d=e.target.closest('[data-rdel]');
    if(d)m.rules.splice(+d.dataset.rdel,1);else if(e.target.closest('[data-madd]'))(m.rules=m.rules||[]).push({f:'rsi',op:'le',a:60,b:null});else if(e.target.closest('[data-mdel]'))l.splice(+w.dataset.mi,1);else return;multiSave(l);});
  box.addEventListener('change',e=>{const w=e.target.closest('[data-mi]');if(!w)return;const l=cp(),m=l[+w.dataset.mi],k=e.target.dataset.mk,r=e.target.closest('[data-rk]');
    if(k)m[k]=e.target.type==='checkbox'?e.target.checked:e.target.value.trim();
    else if(r){const x=m.rules[+r.closest('[data-ri]').dataset.ri],f=r.dataset.rk;x[f]=f==='a'||f==='b'?(r.value===''?null:+r.value):r.value;}else return;multiSave(l);});
}

function setupPlus(){
  if(!LOCAL)return;rsLoad();foLoad().catch(()=>{});setupMulti();renderDividends();
  const openBy=e=>{const u=e.target.closest('a[data-url]');if(u){e.preventDefault();openExternal(u.dataset.url);return;}
    const a=e.target.closest('a[data-open]');if(!a)return;e.preventDefault();const [ex,code]=a.dataset.open.split(':');location.hash='#analysis';applySource(ex,code);fetchSymbol(code,ex);};
  for(const id of ['#plusCard','#foBox']){const el=$(id);if(el)el.addEventListener('click',openBy);}
  if($('#dvGo'))$('#dvGo').addEventListener('click',runDividends);
  if($('#crGo'))$('#crGo').addEventListener('click',runCorrelation);
  const rb=$('#rbBox');if(rb){
    rb.addEventListener('click',e=>{const b=e.target.closest('[data-rbs]');if(!b)return;const ex=b.dataset.ex,s=rkSummaries().find(x=>x.ex===ex);if(!s)return;
      if(b.dataset.rbs==='clear')rbSet(ex,Object.fromEntries(rbHoldings(s).map(h=>[h.code,null])));else rbSet(ex,rbSuggest(s,b.dataset.rbs,rkLimits().posMax));renderRebalance();});
    rb.addEventListener('change',e=>{const i=e.target.closest('[data-rbt]');if(!i)return;const v=i.value===''?null:+i.value;if(v!=null&&!(v>=0&&v<=100))return;rbSet(i.dataset.ex,{[i.dataset.rbt]:v});renderRebalance();});}
}
