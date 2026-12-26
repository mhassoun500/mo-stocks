/* ================= dashboard (Phase 6): markets, portfolio, opportunities, alerts, events ================= */
/* trading hours and holidays */
/* 2.18: which market an opportunity belongs to, beside its name */
function mkBadge(ex){const n=SRC_MK[ex];return n?'<span class="mk-badge mk-'+esc(ex)+'" title="'+esc(_t('السوق'))+'">'+esc(_t(n))+'</span>':'';}
const SESSIONS={SR:{tz:'Asia/Riyadh',days:[0,1,2,3,4],open:600,close:900,ar:'السوق السعودية'},
  CA:{tz:'Africa/Cairo',days:[0,1,2,3,4],open:600,close:870,ar:'البورصة المصرية'},
  US:{tz:'America/New_York',days:[1,2,3,4,5],open:570,close:960,ar:'السوق الأمريكية'}};
const WD={Sun:0,Mon:1,Tue:2,Wed:3,Thu:4,Fri:5,Sat:6};
function zoneClock(tz,now){const p=new Intl.DateTimeFormat('en-US',{timeZone:tz,weekday:'short',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(now);
  const g=t=>(p.find(x=>x.type===t)||{}).value;return{day:WD[g('weekday')],min:(+g('hour'))*60+(+g('minute')),date:g('year')+'-'+g('month')+'-'+g('day')};}
const dayPlus=(date,n)=>new Date(Date.parse(date+'T00:00:00Z')+n*864e5).toISOString().slice(0,10);
const dowOf=date=>new Date(date+'T00:00:00Z').getUTCDay();
/* New York holidays by rule (the exchange's own), so every year is right without a list */
const US_HOL={};
function usHolidays(y){
  if(US_HOL[y])return US_HOL[y];const D=(m,d)=>y+'-'+String(m).padStart(2,'0')+'-'+String(d).padStart(2,'0');
  const nth=(m,dow,n)=>{const f=dowOf(D(m,1));return D(m,1+(dow-f+7)%7+(n-1)*7);},lastMon=()=>dayPlus(D(6,1),-((dowOf(D(6,1))+6)%7||7));
  const seen=d=>dowOf(d)===6?dayPlus(d,-1):dowOf(d)===0?dayPlus(d,1):d;
  const a=y%19,b=Math.floor(y/100),c=y%100,h=(19*a+b-Math.floor(b/4)-Math.floor((b-Math.floor((b+8)/25)+1)/3)+15)%30,l=(32+2*(b%4)+2*Math.floor(c/4)-h-c%4)%7,m=Math.floor((a+11*h+22*l)/451),em=Math.floor((h+l-7*m+114)/31),ed=(h+l-7*m+114)%31+1;
  const full=new Set([nth(1,1,3),nth(2,1,3),dayPlus(D(em,ed),-2),lastMon(),seen(D(6,19)),seen(D(7,4)),nth(9,1,1),nth(11,4,4),seen(D(12,25))]);
  if(dowOf(D(1,1))!==6)full.add(seen(D(1,1)));        /* a Saturday New Year is not moved to Friday */
  const early=new Set([dayPlus(nth(11,4,4),1),D(12,24),D(7,3)].filter(d=>{const w=dowOf(d);return w>0&&w<6&&!full.has(d);}));   /* 13:00 close */
  return US_HOL[y]={full,early};}
const FIXED_HOL={SR:['02-22','09-23'],CA:['01-07']};    /* fixed days only; Eids and moved holidays are seen from the market itself */
const SEEN_HOL={};                                      /* ex -> date: today, when the market should be open but no company has traded */
function isHoliday(ex,date){return SEEN_HOL[ex]===date||(ex==='US'?usHolidays(+date.slice(0,4)).full.has(date):(FIXED_HOL[ex]||[]).includes(date.slice(5)));}
const closeMin=(ex,date)=>ex==='US'&&usHolidays(+date.slice(0,4)).early.has(date)?780:SESSIONS[ex].close;
const isSession=(ex,date)=>SESSIONS[ex].days.includes(dowOf(date))&&!isHoliday(ex,date);
/* open or closed now, minutes until the next change, minutes since the last close, and whether today is a holiday or a short day */
function marketStatus(ex,now){
  const s=SESSIONS[ex];if(!s)return null;now=now||new Date();const c=zoneClock(s.tz,now),today=isSession(ex,c.date),end=closeMin(ex,c.date);
  const open=today&&c.min>=s.open&&c.min<end;let mins=null,since=0;
  if(open)mins=end-c.min;
  else{for(let d=0;d<16;d++){const x=dayPlus(c.date,d);if(isSession(ex,x)&&(d>0||c.min<s.open)){mins=d*1440+s.open-c.min;break;}}
    since=null;for(let d=0;d<16;d++){const x=dayPlus(c.date,-d);if(isSession(ex,x)&&(d>0||c.min>=end)){since=d*1440+c.min-closeMin(ex,x);break;}}}
  return{ex,open,mins,since,holiday:s.days.includes(c.day)&&isHoliday(ex,c.date),early:today&&end!==s.close,date:c.date};
}
/* is the last candle still being formed? (the data is 15 minutes late, so the first 20 minutes after the close count too) */
function candleOpen(ex,D,now){
  if(!D||!D.length||!SESSIONS[ex])return false;const st=marketStatus(ex,now);
  return(st.open||(st.since!=null&&st.since<20))&&new Date(D[D.length-1].t).toISOString().slice(0,10)===st.date;}
/* a holiday the calendar does not know (Eid, a moved day): half an hour into the session nothing has traded today */
const SESS={at:0};
async function checkSessions(now){
  if(!LOCAL)return;now=now||new Date();if(now-SESS.at<10*60000)return;SESS.at=+now;
  const ask=Object.keys(SESSIONS).filter(ex=>{const c=zoneClock(SESSIONS[ex].tz,now);if(SEEN_HOL[ex]&&SEEN_HOL[ex]!==c.date)delete SEEN_HOL[ex];
    return SESSIONS[ex].days.includes(c.day)&&c.min>=SESSIONS[ex].open+45;});
  if(!ask.length)return;const j=await api('/api/session',{ex:ask.join(',')}).catch(()=>null);if(!j||!j.ok)return;
  for(const ex of ask){const d=j.days[ex];if(!d)continue;const c=zoneClock(SESSIONS[ex].tz,now);
    if(new Date(d).toISOString().slice(0,10)<c.date)SEEN_HOL[ex]=c.date;else delete SEEN_HOL[ex];}
}
/* the words alone are timeframe names in the dictionary ('Hourly', 'Daily'), so the units here are spelt out */
const DUR_U=EN?{d:'d',h:'h',m:'min'}:{d:'يوم',h:'ساعة',m:'دقيقة'};
const durText=m=>m>=1440?NUM(Math.floor(m/1440))+' '+DUR_U.d+(m%1440>=60?' '+NUM(Math.floor((m%1440)/60))+' '+DUR_U.h:''):m>=60?NUM(Math.floor(m/60))+' '+DUR_U.h+(m%60?' '+NUM(m%60)+' '+DUR_U.m:''):NUM(m)+' '+DUR_U.m;

/* the strongest buy setups of the last scan */
function topOpportunities(scan,n){if(!scan||!scan.rows)return[];
  return scan.rows.filter(r=>r.stance==='buy').sort((a,b)=>(b.conf||0)-(a.conf||0)||(b.q||0)-(a.q||0)).slice(0,n||5);}

const H={busy:false};
/* 2.18.2: the main indices of the three markets */
const fmtIdx=new Intl.NumberFormat('en-US',{maximumFractionDigits:2,minimumFractionDigits:2});
function idxSpark(v){const a=(v||[]).filter(x=>x!=null&&isFinite(x));if(a.length<2)return'';
  const lo=Math.min(...a),hi=Math.max(...a),sp=hi-lo||1,w=140,h=26,pts=a.map((x,i)=>(i*w/(a.length-1)).toFixed(1)+','+(h-2-(x-lo)/sp*(h-4)).toFixed(1)).join(' ');
  return '<svg viewBox="0 0 '+w+' '+h+'" preserveAspectRatio="none" aria-hidden="true"><polyline fill="none" stroke="'+(a[a.length-1]>=a[0]?'var(--up)':'var(--down)')+'" stroke-width="1.6" points="'+pts+'"/></svg>';}
const IDX_CUR={SAR:'ريال',EGP:'جنيه'};
function idxWhen(x){const t=x.updated?Date.parse(x.updated):x.at;if(!t||!isFinite(t))return'';
  const d=new Date(t),today=d.toDateString()===new Date().toDateString();   /* today: the time only, so the card stays one size */
  return new Intl.DateTimeFormat(EN?'en-GB':'ar-EG-u-nu-latn',today?{hour:'2-digit',minute:'2-digit'}:{day:'numeric',month:'short'}).format(d);}
function idxCard(x){
  const head='<span class="k"><b>'+esc(_t(x.short))+'</b></span>',open=x.open||('XX:'+x.code);
  if(!x.ok)return '<div class="metric idx-card na" title="'+esc(_t(x.name))+' — '+esc(_t(x.error||''))+'">'+head+'<span class="v">—</span><span class="s">'+esc(_t('غير متاح'))+'</span>'+(x.source?'<span class="s src">'+esc(_t(x.source))+'</span>':'')+'</div>';
  const local=!!x.source&&x.ex==='GOLD'&&x.cur;   /* a local gram price, read from the source's page */
  const tip=_t(x.name)+(x.month!=null?' · '+_t('آخر شهر')+' '+(x.month>=0?'+':'')+(x.month*100).toFixed(1)+'%':'')+(local?' · '+_t('الرسم عند الضغط محسوب من الأونصة وسعر الصرف'):'');
  return '<a href="#" class="metric idx-card'+(local?' local':'')+'" data-open="'+esc(open)+'" title="'+esc(tip)+'">'+head
    +'<span class="v">'+NUM(fmtIdx.format(x.last))+(x.cur?'<small>'+esc(_t(IDX_CUR[x.cur]||x.cur))+'</small>':'')+'</span>'
    +'<span class="s">'+(x.chg!=null?chgSpan(x.chg):'')+(x.offline?' · '+esc(_t('محفوظ')):'')+'</span>'
    +(x.buy?'<span class="s">'+esc(_t('شراء'))+' '+NUM(fmtIdx.format(x.buy))+'</span>':'')
    +(local?'<span class="s src">'+esc(_t(x.source))+(idxWhen(x)?' · '+NUM(esc(idxWhen(x))):'')+'</span>':idxSpark(x.spark))+'</a>';}
const IDX_GROUPS=[['SR',()=>SESSIONS.SR.ar],['CA',()=>SESSIONS.CA.ar],['US',()=>SESSIONS.US.ar],['GOLD',()=>'الذهب']];
function indicesHTML(items){
  return IDX_GROUPS.map(([ex,nm])=>{const g=(items||[]).filter(x=>x.ex===ex);if(!g.length)return'';
    return '<div class="idx-group" style="--n:'+g.length+'"><h4>'+esc(_t(nm()))+'</h4><div class="idx-cards">'+g.map(idxCard).join('')+'</div></div>';}).join('');}
async function renderIndices(){const box=$('#homeIdx');if(!box)return;
  const j=await api('/api/indices').catch(()=>null);
  if(!j||!j.ok){box.innerHTML='<p class="small err">'+esc(_t('تعذّر جلب المؤشرات.'))+'</p>';return;}
  box.innerHTML=indicesHTML(j.items);
  /* one row: what the frames and gaps take, so the rest is shared equally between the cards */
  const groups=box.querySelectorAll('.idx-group').length,cards=box.querySelectorAll('.idx-card').length;
  box.style.setProperty('--cnt',cards||1);box.style.setProperty('--fix',(groups*18+Math.max(0,groups-1)*12+Math.max(0,cards-groups)*8+2)+'px');
  const note=$('#homeIdxNote');if(note)note.hidden=!j.items.some(x=>!x.ok&&/TradingView/.test(x.error||''));}
async function renderHome(){
  if(!$('#view-home')||H.busy)return;H.busy=true;
  try{
    const now=new Date();await checkSessions(now);
    $('#homeMarkets').innerHTML=Object.keys(SESSIONS).map(ex=>{const st=marketStatus(ex,now);
      return '<div class="metric" data-hx="'+ex+'"><span class="k">'+esc(_t(SESSIONS[ex].ar))+'</span><span class="v"><span class="kind '+(st.open?'s':'n')+'">'+esc(_t(st.open?'مفتوحة':st.holiday?'عطلة':'مغلقة'))+'</span></span>'
        +'<span class="s">'+esc(_t(st.open?'تغلق بعد':'تفتح بعد'))+' '+durText(st.mins)+(st.early?' · '+esc(_t('إغلاق مبكر اليوم')):'')+'</span><span class="s" data-idx="'+ex+'"></span></div>';}).join('');
    for(const ex of Object.keys(SESSIONS))api('/api/index',{ex,range:'1mo'}).then(j=>{const el=$('[data-idx="'+ex+'"]');if(!el||!j||!j.ok||!j.rows||j.rows.length<2)return;
      const r=j.rows,ch=r[r.length-1][4]/r[r.length-2][4]-1;el.innerHTML=esc(_t(j.label||''))+' '+chgSpan(ch);}).catch(()=>{});
    renderIndices();renderBreadth();
    /* portfolio */
    if(!J.loaded)await loadJournal();
    const s=weekSummary(J.all),curs=Object.keys(s.cur);
    $('#homePort').innerHTML=curs.length?curs.map(c=>{const x=s.cur[c];return '<div class="metric"><span class="k">'+esc(_t('المفتوحة'))+' ('+esc(purCurLabel(c))+')</span><span class="v">'+(x.value?NUM(fmtMoney.format(x.value)):'—')+'</span>'
        +'<span class="s">'+NUM(x.n)+' '+esc(_t('صفقة'))+(x.value?' · <b style="color:'+(x.pl>=0?'var(--up)':'var(--down)')+'">'+NUM(fmtMoney.format(x.pl))+'</b>':'')+(x.noPrice?' · '+NUM(x.noPrice)+' '+esc(_t('بلا سعر حديث')):'')+'</span></div>';}).join('')
      :'<p class="small muted">'+esc(_t('لا توجد صفقات مفتوحة. سجّلها من «الصفقات والمحفظة».'))+'</p>';
    /* opportunities of the three markets, each with the time of its own last scan */
    await renderHomeOpp();
    /* alerts */
    const log=(await Store.get('alertLog',[])).slice(0,5);
    $('#homeAlerts').innerHTML=log.length?'<ul class="list">'+log.map(l=>'<li class="plain"><span>'+esc(alertText(l))+'</span><br><span class="d">'+fmtLocalTime.format(new Date(l.t))+'</span></li>').join('')+'</ul>'
      :'<p class="small muted">'+esc(_t('لا توجد تنبيهات بعد.'))+'</p>';
    /* events of the week */
    if(LOCAL&&!CAL.events)await loadCalendar(false).catch(()=>{});
    const groups=calendarRows(CAL.events,calAssets(W.items,J.all),{days:7});
    $('#homeEvents').innerHTML=groups.length?calendarHTML(groups):'<li class="plain"><p class="small muted">'+esc(_t('لا أحداث معروفة هذا الأسبوع لأسهمك.'))+'</p></li>';
    $('#homeMeta').textContent=fmtLocal.format(now);
  }finally{H.busy=false;}
}
function setupHome(){
  if(!$('#view-home'))return;
  $('#view-home').addEventListener('click',e=>{const x=e.target.closest('a[data-ext]');if(x){e.preventDefault();openExternal(x.getAttribute('href'));return;}
    const a=e.target.closest('a[data-open]');if(!a)return;e.preventDefault();const [ex,code]=a.dataset.open.split(':');
    location.hash='#analysis';applySource(ex,code);fetchSymbol(code,ex);});
  $('#homeCheck').addEventListener('click',()=>{location.hash='#watch';checkWatchlist(true);});
  $('#homeScan').addEventListener('click',()=>{location.hash='#scanner';});
}
