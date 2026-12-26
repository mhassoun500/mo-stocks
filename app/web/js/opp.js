/* ---------- periodic opportunity scan of the three markets (2.20, reworked in 2.21-2.23) ----------
   Runs in the background while the program is open, one market at a time, and keeps the strongest buy setups of each market
   under its own key. During the session the result is provisional (today's candle is not finished); one more scan runs after
   the close, and only that one is written to the record and can send an alert. It never touches the scanner page. */
const OPP_MK=[{ex:'SR',size:null},{ex:'CA',size:null},{ex:'US',size:'500'}];
const OPP_KEEP=60,OPP_LOG_TOP=10,OPP_AFTER=35;   /* minutes after the close: the closing auction plus the 15-minute delay of the data */
const OPP={running:false,stop:false,cur:'',done:0,total:0,err:{},hold:{},fails:{}};

/* the interval the user typed, kept inside a range that does not hammer the free data sources */
function oppInterval(v){v=+v;return isFinite(v)&&v>0?Math.min(1440,Math.max(15,Math.round(v))):60;}
/* scan now? A market with no saved result is scanned once even when closed, so the card is never empty. An open one is
   scanned again after the interval. A closed one is scanned once more after its close (o.since: minutes since the close),
   then keeps that result. After a refusal or a stop nothing runs before o.hold. */
function oppDue(o){
  if(o.hold&&o.now<o.hold)return false;
  if(!o.lastAt)return true;
  if(!o.open)return o.since!=null&&o.since>=OPP_AFTER&&o.lastAt<o.now-(o.since-OPP_AFTER)*60000;
  return o.now-o.lastAt>=oppInterval(o.interval)*60000;
}
/* minutes to wait after n refusals in a row: 15, 30, 60… never more than the interval (at least 15) */
function oppBackoff(n,interval){return Math.min(Math.max(15,oppInterval(interval)),15*Math.pow(2,Math.max(0,n-1)));}
/* compact saved rows of one scan: only buy setups; the quality score first, then the strength of the signal.
   In the Saudi market the order is half quality, half relative strength (see plus.js).
   A company whose last candle is more than a week older than the market's is suspended or not traded: left out. */
function oppPick(rows,n,ex){
  const sc=r=>typeof oppScore==='function'?oppScore(r,ex):(r.q||0);
  const newest=Math.max(0,...(rows||[]).map(r=>r&&r.t||0));
  return(rows||[]).filter(r=>r&&r.stance==='buy'&&!(r.t&&newest-r.t>7*DAY)).sort((a,b)=>sc(b)-sc(a)||(b.conf||0)-(a.conf||0)).slice(0,n||OPP_KEEP)
    .map(r=>({symbol:r.symbol,code:r.code,name:r.name,nameEn:r.nameEn,price:r.price,conf:r.conf,q:r.q,rs:r.rs==null?null:r.rs,dv:r.dv||null,t:r.t||null,auto:r.auto||'',fairDisc:r.fairDisc==null?null:r.fairDisc}));
}
/* a scan that reached fewer than half of the companies is a refusal by the data source, not a result: the old result stays */
function oppUsable(reached,total){return total>0&&reached>=Math.ceil(total*0.5);}

/* Sharia: the published lists first, then the program's own first check for US stocks */
function oppSharia(r,ex){const i=shariaInfo(r.code,ex);if(i)return i;
  return r.auto?{s:r.auto==='ok'?'auto_ok':'auto_no',word:r.auto==='ok'?'متوافق مبدئيًا':'غير متوافق مبدئيًا',count:'',head:'فحص مبدئي تلقائي',refs:[]}:null;}
function oppAllowed(r,ex){const i=oppSharia(r,ex);return!!i&&(i.s==='ok'||i.s==='auto_ok');}
const oppShow=(rows,ex)=>(P.opp&&P.opp.sharia)?rows.filter(r=>oppAllowed(r,ex)):rows;

async function oppScanMarket(m){
  const u=await api('/api/universe',m.size?{ex:m.ex,size:m.size}:{ex:m.ex}).catch(()=>null);
  if(!u||!u.ok||!u.items||!u.items.length)return{ok:false,why:'تعذّر جلب قائمة الشركات.'};
  const items=u.items,rows=[];let reached=0,lost=[];OPP.total=items.length;OPP.done=0;
  const pass=async list=>{let idx=0;
    const worker=async()=>{while(!OPP.stop&&idx<list.length){const it=list[idx++];
      try{const j=await api('/api/history',{code:it.symbol,ex:m.ex==='US'?'US':'XX',range:'1y',lite:'1'});
        if(!j.ok){if(!j.notFound)lost.push(it);else reached++;}
        else{reached++;if(j.rows.length>=60){const D=rowsToData(j.rows),I=computeInd(D);
          const A=analyzeCore(D,I,{span:Math.min(250,D.length),sens:5,zoneCount:6,stopMult:P.ana.stopMult});
          if(A)rows.push({symbol:it.symbol,code:it.symbol.replace(/\.(SR|CA)$/,''),name:it.short||it.name,nameEn:it.nameEn||it.name,price:A.close,stance:A.stance,conf:A.dirStrength,...(x=>({q:x.q,m12:x.m12,dv:x.dv}))(scanExtras(D,I,A)),t:D[D.length-1].t,auto:it.shariaAuto||''});}}}
      catch(e){lost.push(it);}
      OPP.done=Math.min(items.length,reached+lost.length);if(OPP.done%20===0)oppMeta();}};
    await Promise.all([worker(),worker(),worker()]);};
  await pass(items);
  if(!OPP.stop&&lost.length&&oppUsable(reached,items.length)){const again=lost;lost=[];await pass(again);}   /* one more try for the few that failed */
  if(OPP.stop)return{ok:false,stopped:true,why:'أُوقف الفحص.'};
  if(!oppUsable(reached,items.length))return{ok:false,why:'مصدر البيانات رفض معظم الطلبات؛ بقيت نتيجة آخر فحص.'};
  rsRank(rows);await rsSave(m.ex,rows);
  const top=oppPick(rows,OPP_KEEP,m.ex);
  if(top.length&&typeof scanFairOf==='function'){
    const d=await api('/api/scanfund',m.size?{ex:m.ex,size:m.size}:{ex:m.ex}).catch(()=>null);
    if(d&&d.ok)for(const r of top){const x=scanFairOf(d,r,m.ex);r.fairDisc=x?x.disc:null;const s=safetyChecks(d.f[r.code]);r.safeN=safeCount(d.f[r.code]);r.safe=s&&r.safeN?s.warn.map(w=>({text:w.text})):null;}}
  const st=marketStatus(m.ex,new Date()),fin=!st.open&&st.since>=OPP_AFTER;
  await Store.set('opp:'+m.ex,{ex:m.ex,at:Date.now(),n:items.length,reached,rows:top,fin});
  if(fin)await oppRecord(m.ex,top);
  return{ok:true,n:top.length};
}
function oppMeta(extra){
  const h=OPP.running?esc(_t('جارٍ فحص')+' '+_t(SESSIONS[OPP.cur].ar))+(OPP.total?' · '+NUM(OPP.done+' / '+OPP.total):''):esc(extra||'');
  for(const id of ['#oppMeta','#homeOppMeta']){const el=$(id);if(el)el.innerHTML=h;}
}
/* one pass over the markets that are due (or all the chosen ones when forced) */
async function oppRun(force){
  if(!LOCAL||OPP.running||SC.running)return;
  OPP.running=true;OPP.stop=false;let did=false,stopped=false;
  try{for(const m of OPP_MK){
      if(OPP.stop)break;
      if(!(P.opp&&P.opp.mk&&P.opp.mk[m.ex]))continue;
      const last=await Store.get('opp:'+m.ex,null),now=Date.now(),st=marketStatus(m.ex,new Date(now));
      if(!force&&!oppDue({open:st.open,since:st.since,hold:OPP.hold[m.ex],lastAt:last&&last.at,now,interval:P.opp.interval}))continue;
      OPP.cur=m.ex;OPP.done=0;OPP.total=0;oppMeta();
      const r=await oppScanMarket(m).catch(e=>{reportError('opp',e&&e.message,e&&e.stack);return{ok:false,why:'خطأ غير متوقع.'};});
      OPP.err[m.ex]=r.ok||r.stopped?'':(r.why||'');did=did||r.ok;stopped=stopped||!!r.stopped;
      if(r.ok){OPP.fails[m.ex]=0;OPP.hold[m.ex]=0;}
      else if(!r.stopped){OPP.fails[m.ex]=(OPP.fails[m.ex]||0)+1;OPP.hold[m.ex]=Date.now()+oppBackoff(OPP.fails[m.ex],P.opp.interval)*60000;}
      await renderHomeOpp();}
  }finally{
    if(OPP.stop==='user'){const till=Date.now()+oppInterval(P.opp.interval)*60000;for(const m of OPP_MK)OPP.hold[m.ex]=till;}   /* stopped by hand: not again before a full interval */
    OPP.running=false;}
  oppMeta(stopped?_t('أُوقف الفحص.'):did?_t('اكتمل الفحص')+' · '+fmtLocalTime.format(new Date()):'');
}
async function oppTick(){if(P.opp&&P.opp.on)await oppRun(false);}

/* ---- home card: every market with its own last-scan time ---- */
function oppRowHTML(r,ex){const sh=oppSharia(r,ex);
  return '<li><span class="kind s" title="'+esc(_t('درجة الجودة'))+'">'+NUM(r.q||0)+'</span><span><a href="#" data-open="'+esc(ex)+':'+esc(r.code)+'"><b>'+esc(EN?(r.nameEn||r.name):r.name)+'</b></a> <span class="small muted num">'+esc(r.code)+'</span> '+mkBadge(ex)+' '+(sh?shariaTagHTML(sh):'')+safeBadge(r.safeN,r.safe)+(typeof liqBadge==='function'?liqBadge(r):'')
    +' <span class="small muted">'+NUM(fp(r.price))+' · '+esc(_t('قوة الإشارة'))+' '+NUM((r.conf||0)+'/100')+(r.rs!=null?' · '+esc(_t('قوة السهم'))+' '+NUM(r.rs):'')+(r.fairDisc!=null?' · '+esc(_t('السعر العادل'))+' '+NUM((r.fairDisc>=0?'+':'')+r.fairDisc.toFixed(0)+'%'):'')+'</span></span></li>';}
async function renderHomeOpp(){
  const box=$('#homeOpp');if(!box)return;const parts=[];
  for(const m of OPP_MK){
    if(!(P.opp&&P.opp.mk&&P.opp.mk[m.ex]))continue;
    let d=await Store.get('opp:'+m.ex,null);
    if(!d){const ls=await Store.get('lastScan',null);   /* before the first periodic scan: the last manual scan of that market, if any */
      if(ls&&ls.ex===m.ex&&ls.rows)d={at:ls.at,rows:oppPick(ls.rows,OPP_KEEP,m.ex),manual:true};}
    const st=marketStatus(m.ex,new Date()),all=d?d.rows:[],top=oppShow(all,m.ex).slice(0,5);
    let h='<div class="opp-mk"><h3>'+esc(_t(SESSIONS[m.ex].ar))+' <span class="kind '+(st.open?'s':'n')+'">'+esc(_t(st.open?'مفتوحة':st.holiday?'عطلة':'مغلقة'))+'</span></h3>';
    if(!d)h+='<p class="small muted">'+esc(_t(P.opp.on?'لم يُفحص هذا السوق بعد؛ سيبدأ الفحص تلقائيًا.':'شغّل الفحص الدوري من الإعدادات أو اضغط «افحص الآن».'))+'</p>';
    else{h+=top.length?'<ul class="list">'+top.map(r=>oppRowHTML(r,m.ex)).join('')+'</ul>'
        :'<p class="small muted">'+esc(_t(all.length?'لا توجد أسهم متوافقة شرعيًا بين فرص آخر فحص.':'لا توجد أسهم في منطقة شراء في آخر فحص.'))+'</p>';
      h+='<p class="small muted">'+esc(_t(d.manual?'من آخر فحص يدوي للماسح':'آخر فحص')+' · '+fmtLocalTime.format(new Date(d.at)))
        +(d.n?' · '+esc(_t('فُحصت'))+' '+NUM(d.reached+' / '+d.n)+' '+esc(_t('شركة')):'')+'</p>';
      if(st.open)h+='<p class="small muted">⏳ '+esc(_t('نتيجة مؤقتة: شمعة اليوم لم تكتمل، وقد يتغير الحكم عند الإغلاق.'))+'</p>';
      else if(!d.manual&&d.fin===false)h+='<p class="small muted">'+esc(_t('السوق مغلق: هذه آخر نتيجة أثناء الجلسة، ويُعاد الفحص مرة واحدة بأسعار الإغلاق.'))+'</p>';}
    if(OPP.err[m.ex])h+='<p class="small rk-warn">'+esc(_t(OPP.err[m.ex]))+'</p>';
    parts.push(h+'</div>');}
  box.innerHTML=parts.length?parts.join(''):'<p class="small muted">'+esc(_t('كل الأسواق متوقفة في إعدادات الفحص الدوري.'))+'</p>';
}

/* ================= the record of the opportunities: what happened to each one afterwards (2.23) =================
   The strongest ten of every after-close scan are written down on the day they first appear, at that day's close. After 5, 20
   and 60 sessions their change is compared with the market index over the same days. Costs and dividends are not counted. */
const OPP_H=[5,20,60],OPP_LOG_MAX=1500;
/* what a scan adds to the record: a company already written down in the last 30 days is not repeated */
function oppLogAdd(log,ex,rows,now){
  const seen=new Set(log.filter(e=>e.ex===ex&&now-e.day<30*DAY).map(e=>e.code));
  return rows.filter(r=>r.t&&now-r.t<7*DAY&&!seen.has(r.code)).slice(0,OPP_LOG_TOP)
    .map(r=>({ex,code:r.code,symbol:r.symbol,name:r.name,nameEn:r.nameEn,day:r.t,px:r.price,q:r.q,rs:r.rs==null?null:r.rs,conf:r.conf,sh:oppAllowed(r,ex)?1:0,r:{}}));
}
/* the change of the stock and of the index from the entry day's close to h sessions later; only finished periods */
function oppEval(e,rows,idx,upTo){
  const out=Object.assign({},e.r),i=(rows||[]).findIndex(x=>x[0]===e.day);if(i<0)return out;
  const at=t=>{let v=null;for(const x of idx||[]){if(x[0]>t)break;v=x[4];}return v;},b0=at(e.day);
  for(const h of OPP_H){const x=rows[i+h];if(out[h]||!x||(upTo&&x[0]>upTo))continue;
    const b1=at(x[0]);out[h]=[+((x[4]/rows[i][4]-1)*100).toFixed(2),b0&&b1?+((b1/b0-1)*100).toFixed(2):null];}
  return out;
}
/* averages per period: the opportunities, the index, and the share that beat it */
function oppStats(log){
  return OPP_H.map(h=>{const l=log.map(e=>e.r&&e.r[h]).filter(x=>x&&x[1]!=null),n=l.length,av=k=>n?l.reduce((s,x)=>s+x[k],0)/n:null;
    return{h,n,opp:av(0),idx:av(1),diff:n?av(0)-av(1):null,beat:n?l.filter(x=>x[0]>x[1]).length/n:null};});
}
async function oppRecord(ex,top){
  const log=await Store.get('oppLog',[]),add=oppLogAdd(log,ex,top.slice(0,OPP_LOG_TOP),Date.now());
  if(add.length)await Store.set('oppLog',log.concat(add).slice(-OPP_LOG_MAX));
  const say=(P.opp.sharia?add.filter(e=>e.sh):add).slice(0,5);
  if(P.opp.notify&&say.length)await oppNotify(ex,say);
  oppFollow().catch(()=>{});
}
function oppText(ex,l){return'🟢 '+_t('فرص جديدة بعد الإغلاق')+' — '+_t(SESSIONS[ex].ar)+'\n\n'+l.map(e=>'• '+(EN?(e.nameEn||e.name):e.name)+' ('+e.code+'): '+fp(e.px)+' · '+_t('درجة الجودة')+' '+(e.q||0)+(e.sh?' · '+_t('متوافق'):'')).join('\n')+'\n\n'+_t('تحليل فني آلي وليس توصية استثمارية.');}
async function oppNotify(ex,l){
  await apiPost('/api/notify',{title:_t('فرص جديدة بعد الإغلاق')+' — '+_t(SESSIONS[ex].ar),body:l.map(e=>(EN?(e.nameEn||e.name):e.name)+' '+fp(e.px)).join(' · '),desktop:P.alerts.desktop,telegram:P.alerts.telegram,text:oppText(ex,l)}).catch(()=>null);}
/* fill in the periods that have finished; at most 60 companies at a time, each at most once in 20 hours */
const OPF={busy:false};
async function oppFollow(){
  if(!LOCAL||OPF.busy)return;OPF.busy=true;
  try{const log=await Store.get('oppLog',[]),now=Date.now(),need=log.filter(e=>!e.r[60]&&now-e.day>6*DAY&&now-e.day<330*DAY&&now-(e.tr||0)>20*36e5
        &&OPP_H.some(h=>!e.r[h]&&now-e.day>h*1.35*DAY)).slice(0,60);
    if(!need.length)return;const idx={},got={};
    for(const e of need){
      if(!(e.ex in idx)){const j=await api('/api/index',{ex:e.ex,range:'1y'}).catch(()=>null);idx[e.ex]=j&&j.ok?j.rows:null;}
      if(!idx[e.ex])continue;const k=e.ex+e.code;
      if(!(k in got)){const j=await api('/api/history',{code:e.symbol||e.code,ex:e.ex==='US'?'US':'XX',range:'1y',lite:'1'}).catch(()=>null);got[k]=j&&j.ok?j.rows:null;}
      if(!got[k])continue;const st=marketStatus(e.ex,new Date()),last=got[k][got[k].length-1][0];
      e.r=oppEval(e,got[k],idx[e.ex],st.open||st.since<OPP_AFTER?last-1:null);e.tr=now;}
    const fresh=await Store.get('oppLog',[]),by=new Map(need.map(e=>[e.ex+e.code+e.day,e]));   /* a scan may have added entries meanwhile */
    await Store.set('oppLog',fresh.map(e=>by.get(e.ex+e.code+e.day)||e));renderOppLog();
  }finally{OPF.busy=false;}
}
async function renderOppLog(){
  const box=$('#oppLogBox');if(!box)return;const ex=$('#oppLogEx').value,only=$('#oppLogSh').checked;
  const log=(await Store.get('oppLog',[])).filter(e=>(!ex||e.ex===ex)&&(!only||e.sh)),pc=v=>v==null?'—':'<span class="chg '+(v>=0?'up':'dn')+'">'+(v>0?'+':'')+v.toFixed(2)+'%</span>';
  if(!log.length){box.innerHTML='<p class="empty">'+esc(_t('لا فرص مسجّلة بعد. يبدأ السجل من أول فحص بعد إغلاق السوق، وتظهر أول نتيجة بعد 5 جلسات.'))+'</p>';return;}
  const st=oppStats(log),few=st.every(x=>x.n<30);
  box.innerHTML='<div class="tbl-wrap"><table><thead><tr><th>'+esc(_t('المدة'))+'</th><th>'+esc(_t('عدد الفرص'))+'</th><th>'+esc(_t('متوسط الفرص'))+'</th><th>'+esc(_t('متوسط المؤشر'))+'</th><th>'+esc(_t('الفارق'))+'</th><th>'+esc(_t('نسبة ما تفوّق على المؤشر'))+'</th></tr></thead><tbody>'
    +st.map(x=>'<tr><td>'+NUM(x.h)+' '+esc(_t('جلسة'))+'</td><td>'+NUM(x.n)+'</td><td>'+pc(x.opp)+'</td><td>'+pc(x.idx)+'</td><td><b>'+pc(x.diff)+'</b></td><td>'+(x.beat==null?'—':NUM(Math.round(x.beat*100)+'%'))+'</td></tr>').join('')+'</tbody></table></div>'
    +(few?'<p class="small muted">'+esc(_t('العينة أقل من 30 فرصة مكتملة، فالأرقام مؤشر أولي لا حكم.'))+'</p>':'')
    +'<details><summary class="small">'+esc(_t('آخر الفرص المسجّلة'))+' ('+NUM(log.length)+')</summary><div class="tbl-wrap"><table><thead><tr><th>'+esc(_t('السهم'))+'</th><th>'+esc(_t('يوم التسجيل'))+'</th><th>'+esc(_t('سعر الإغلاق'))+'</th><th>'+esc(_t('الجودة'))+'</th>'+OPP_H.map(h=>'<th>'+NUM(h)+' '+esc(_t('جلسة'))+'</th>').join('')+'</tr></thead><tbody>'
    +log.slice().reverse().slice(0,60).map(e=>'<tr><td>'+mkBadge(e.ex)+' <a href="#" data-open="'+esc(e.ex)+':'+esc(e.code)+'">'+esc(EN?(e.nameEn||e.name):e.name)+'</a></td><td>'+esc(fmtDate.format(e.day))+'</td><td>'+NUM(fp(e.px))+'</td><td>'+NUM(e.q||0)+'</td>'+OPP_H.map(h=>'<td>'+(e.r[h]?pc(e.r[h][0]):'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div></details>';
}
function setupOpp(){
  const go=()=>{OPP.hold={};oppRun(true);};
  for(const id of ['#oppNow','#homeOppNow']){const b=$(id);if(b)b.addEventListener('click',go);}
  const s=$('#oppStop');if(s)s.addEventListener('click',()=>{if(OPP.running)OPP.stop='user';});
  $$('#oppSet [data-pref]').forEach(el=>el.addEventListener('change',()=>{if(el.dataset.pref==='opp.interval')setPref('opp.interval',oppInterval(el.value));const h=$('#homeOppSh');if(h)h.checked=!!P.opp.sharia;renderHomeOpp();}));
  const sh=$('#homeOppSh');if(sh){sh.checked=!!P.opp.sharia;sh.addEventListener('change',()=>{setPref('opp.sharia',sh.checked);const p=$('#pOppSh');if(p)p.checked=sh.checked;renderHomeOpp();});}
  if($('#oppLogBox')){for(const id of ['#oppLogEx','#oppLogSh'])$(id).addEventListener('change',renderOppLog);
    $('#oppLogBox').addEventListener('click',e=>{const a=e.target.closest('a[data-open]');if(!a)return;e.preventDefault();const [ex,code]=a.dataset.open.split(':');location.hash='#analysis';applySource(ex,code);fetchSymbol(code,ex);});}
}
