/* OPUS 2.0: one immutable first selection per fixture and mechanism. */
(function(root){
'use strict';
const names={HOME:'MS 1',DRAW:'MS X',AWAY:'MS 2',U25:'2,5 Alt',O25:'2,5 Üst',BTTS_YES:'KG Var',BTTS_NO:'KG Yok'};
const band=p=>String(Math.min(90,Math.floor(p*10)*10));
const key=r=>[r.source,r.league,new Date(r.kickoffAt).toISOString().slice(0,10),r.home?.trim().toLowerCase(),r.away?.trim().toLowerCase()].join('|');
function collect(records,now=Date.now()){
 const first=new Map();
 for(const r of records||[]){const c=Date.parse(r.createdAt),k=Date.parse(r.kickoffAt);if(!['system','opus'].includes(r.source)||r.modelVersion!=='2.0'||!r.forwardTestEligible||!(c<k)||c>now||!names[r.market]||!Number.isFinite(r.p)||r.p<0||r.p>1||!(r.source==='opus'?r.tier==='OPUS':['ADAY','İZLEME'].includes(r.tier)))continue;
 const id=key(r);if(!first.has(id)||c<Date.parse(first.get(id).createdAt))first.set(id,r);}
 return [...first.values()].filter(r=>r.status==='SETTLED'&&typeof r.won==='boolean'&&Date.parse(r.kickoffAt)<=Date.parse(r.settledAt)&&Date.parse(r.settledAt)<=now).map(r=>({...r,k:Date.parse(r.kickoffAt),band:band(r.p)})).sort((a,b)=>b.k-a.k||String(a.id).localeCompare(String(b.id)));
}
function filter(rows,f={}){return rows.filter(r=>(!f.source||r.source===f.source)&&(!f.days||r.k>=f.now-f.days*86400000)&&(!f.league||r.league===f.league)&&(!f.market||r.market===f.market)&&(!f.band||r.band===f.band)&&(!f.team||[r.home,r.away].includes(f.team))&&(!f.tier||r.tier===f.tier));}
function stats(rows){const n=rows.length,w=rows.filter(r=>r.won).length,rate=n?w/n:null,z=1.96;const odds=rows.filter(r=>Number.isFinite(r.referenceOdds)&&r.referenceOdds>1);return {n,w,rate,lower:n?(rate+z*z/(2*n)-z*Math.sqrt(rate*(1-rate)/n+z*z/(4*n*n)))/(1+z*z/n):null,mean:n?rows.reduce((s,r)=>s+r.p,0)/n:null,brier:n?rows.reduce((s,r)=>s+(r.p-Number(r.won))**2,0)/n:null,oddsN:odds.length,roi:odds.length?odds.reduce((s,r)=>s+(r.won?r.referenceOdds-1:-1),0)/odds.length:null};}
function groups(rows,fn){const m=new Map();for(const r of rows)for(const k of new Set([].concat(fn(r)))){if(!m.has(k))m.set(k,[]);m.get(k).push(r);}return [...m].map(([key,a])=>({key,...stats(a)})).sort((a,b)=>b.lower-a.lower||b.n-a.n);}
function upcoming(d,now=Date.now()){return d.version==='2.0'?(d.predictions||[]).filter(p=>Date.parse(p.kickoffAt)>now):[];}
function fresh(d,now=Date.now()){const age=now-Date.parse(d.updatedAt);return d.version==='2.0'&&age>=0&&age<=2*(d.refreshIntervalMinutes||30)*60000&&!d.freshness?.fixtureStale;}
function freshnessReason(d,p,now=Date.now()){
 const age=now-Date.parse(d.updatedAt),reasons=[];
 if(d.version!=='2.0')reasons.push('V2 veri yayını bekleniyor');
 if(!Number.isFinite(age)||age<0)reasons.push('Yayın zamanı doğrulanamadı');
 else if(age>2*(d.refreshIntervalMinutes||30)*60000)reasons.push('Son yayın '+Math.floor(age/60000)+' dakika önce');
 if(d.freshness?.fixtureStale)reasons.push('Fikstür kaynağı doğrulanamadı');
 if(p===null)reasons.push('Maç son yayımlanan analizde yok');
 else if(p&&!reliable(p))reasons.push('Lig / kaynak kontrolü başarısız');
 return reasons.join(' · ');
}
function marketInfo(c,p,source){
 if(!c)return {marketP:null,edge:null,odds:null};
 const valid=x=>Number.isFinite(x)&&x>=0&&x<=1;
 const mp=valid(c.marketP)?c.marketP:valid(p?.market?.[c.market])?p.market[c.market]:null;
 return {marketP:mp,edge:mp!==null&&valid(c.p)?c.p-mp:null,odds:Number.isFinite(c.referenceOdds)&&c.referenceOdds>1?c.referenceOdds:null};
}
function waitingRows(d,f,now){return filter(validSelections(d,now).filter(r=>r.status==='PENDING').map(r=>({...r,k:Date.parse(r.kickoffAt),band:band(r.p)})),{...f,now}).map(r=>({...r,waitingStatus:r.k>now?'MAÇ BEKLENİYOR':'SONUÇ BEKLENİYOR'})).sort((a,b)=>a.k-b.k);}
function reliable(p){return !!p&&p.sourceReliable!==false&&!(p.candidates||[]).some(c=>String(c.reason||'').includes('Kaynak kontrolü başarısız'));}
function displayDecision(p,d,now=Date.now()){
 const c=p.decision||{},watch=(p.candidates||[]).filter(x=>x.tier==='İZLEME').sort((a,b)=>b.p-a.p)[0];
 if(!fresh(d,now)||!reliable(p))return {...(c.tier==='ADAY'?c:watch||c),tier:'GÜNCELLEME BEKLENİYOR',reason:'Son analiz güncel veya kaynak doğrulanmış değil; yeni PAS kararı sayılmaz.'};
 return c.tier==='ADAY'?c:watch||c;
}
function validSelections(d,now){return (d.selectionLedger||[]).filter(r=>r.modelVersion==='2.0'&&r.forwardTestEligible&&['system','opus'].includes(r.source)&&names[r.market]&&Date.parse(r.createdAt)<Date.parse(r.kickoffAt)&&Date.parse(r.createdAt)<=now);}
function history(d,now=Date.now()){
 if(Array.isArray(d.decisionHistory))return d.decisionHistory.filter(e=>Date.parse(e.at)<=now&&Date.parse(e.at)<Date.parse(e.kickoffAt));
 // Before first maintenance run, show timestamped existing records; no invented transitions.
 const events=validSelections(d,now).map(r=>({...r,at:r.createdAt,origin:'selection'}));
 if(d.version==='2.0'&&!d.freshness?.fixtureStale)for(const p of d.predictions||[]){if(!reliable(p))continue;const at=p.calculatedAt||d.updatedAt;if(!(Date.parse(at)<Date.parse(p.kickoffAt)&&Date.parse(at)<=now))continue;for(const c of p.candidates||[])if(c.tier==='İZLEME'||c.tier==='ADAY')events.push({...p,...c,at,source:'system',origin:'snapshot'});if(p.opus)events.push({...p,...p.opus,at,source:'opus',origin:'snapshot'});}
 return events.sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
}
const eventKey=e=>[e.id,e.source,e.market].join('|');
function dashboardLists(d,now=Date.now()){
 const future=upcoming(d,now),byId=new Map(future.map(p=>[p.id,p])),events=history(d,now),first=new Map(),last=new Map();
 for(const e of events){const k=eventKey(e);if(!first.has(k))first.set(k,e);last.set(k,e);}
 const locked=validSelections(d,now),settledIds=new Set(locked.filter(r=>r.status==='SETTLED').map(r=>r.id));
 const pending=r=>r.status==='PENDING'&&Date.parse(r.kickoffAt)>now&&!settledIds.has(r.id);
 const current=(p,source,market)=>source==='opus'?(p.opus?.market===market?p.opus:{tier:'PAS',p:p.opusModel?.[market],reason:'Bağımsız OPUS seçimi artık bu pazarda değil.'}):(p.candidates||[]).find(c=>c.market===market);
 function view(r,source){const p=byId.get(r.id),ok=fresh(d,now)&&reliable(p),c=ok?current(p,source,r.market):null,e=last.get(eventKey(r));
 const latest=c||e||r, lastAt=c?p.calculatedAt||d.updatedAt:e?.at||r.createdAt||r.at;
 // A stale-but-previously-reliable snapshot may supply a comparison only for that same market, with its own timestamp.
 const observed=p&&reliable(p)&&!d.freshness?.fixtureStale?current(p,source,r.market):null;
 const at=p?.calculatedAt||d.updatedAt;
 const comparable=observed&&observed.tier===latest.tier&&observed.p===latest.p&&Date.parse(at)<=now&&Date.parse(at)<Date.parse(p.kickoffAt)&&Date.parse(at)>=Date.parse(lastAt);
 const market=comparable?marketInfo({...observed,market:r.market},p,source):marketInfo(latest,null,source);
 return {p:p||r,c:r,latest,confirmed:!!c,changed:!!c&&(c.tier!==r.tier||c.p!==r.p),lastAt,market,marketAt:comparable?at:lastAt,warning:!c?(freshnessReason(d,p||null,now)||'Pazar son analizde doğrulanamadı'):''};}

 const watches=[];
 for(const [k,e] of last){if(e.source!=='system'||e.tier!=='İZLEME'||Date.parse(e.kickoffAt)<=now||settledIds.has(e.id))continue;const v=view(first.get(k), 'system');if(v.confirmed&&v.latest.tier!=='İZLEME')continue;watches.push(v);}
 // Current trustworthy snapshot can contain watches not present in legacy history.
 if(!d.freshness?.fixtureStale)for(const p of future){if(!reliable(p))continue;for(const c of p.candidates||[]){if(c.tier!=='İZLEME'||watches.some(v=>v.p.id===p.id&&v.c.market===c.market))continue;const r={...p,...c,source:'system',at:p.calculatedAt||d.updatedAt};watches.push(view(first.get(eventKey(r))||r,'system'));}}
 const system=locked.filter(r=>r.source==='system'&&pending(r)).map(r=>view(r,'system')),opus=locked.filter(r=>r.source==='opus'&&pending(r)).map(r=>view(r,'opus'));
 // Also display later approved/OPUS markets; never count them as new first selections.
 const extras={system:[],opus:[]};
 function addExtra(r,source){if(Date.parse(r.kickoffAt)<=now||settledIds.has(r.id))return;const target=source==='system'?system:opus,other=extras[source];if([...target,...other].some(v=>v.p.id===r.id&&v.c.market===r.market))return;const v=view(first.get(eventKey(r))||r,source);if(v.latest.tier===(source==='system'?'ADAY':'OPUS'))other.push({...v,observationOnly:true});}
 for(const e of last.values()){if(e.source==='system'&&e.tier==='ADAY')addExtra(e,'system');if(e.source==='opus'&&e.tier==='OPUS')addExtra(e,'opus');}
 if(!d.freshness?.fixtureStale)for(const p of future){if(!reliable(p))continue;const at=p.calculatedAt||d.updatedAt;if(!(Date.parse(at)<=now&&Date.parse(at)<Date.parse(p.kickoffAt)))continue;for(const c of p.candidates||[])if(c.tier==='ADAY')addExtra({...p,...c,at,source:'system'},'system');if(p.opus)addExtra({...p,...p.opus,at,source:'opus'},'opus');}
 return {watches,system,opus,extras,events,locked};
}
const api={collect,filter,stats,groups,band,upcoming,fresh,displayDecision,history,dashboardLists,marketInfo,waitingRows,freshnessReason};if(typeof module!=='undefined')module.exports=api;if(!root.document)return;root.opusDisplayDecision=displayDecision;root.opusPerformanceAPI=api;
const $=id=>document.getElementById(id),esc=x=>String(x??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),pct=x=>Number.isFinite(x)?(x*100).toFixed(1)+'%':'—',num=x=>Number.isFinite(x)?x.toFixed(3):'—',date=x=>new Date(x).toLocaleString('tr-TR',{timeZone:'Europe/Istanbul',dateStyle:'short',timeStyle:'short'}),bandName=x=>`%${x}–${+x+10}`,name=x=>names[x]||x;
let data=null,rows=[],now=Date.now(),initialized=false;const fields=['source','days','league','market','band','team','tier'];
const val=k=>$('v2-'+k).value;const set=(k,v)=>{$('v2-'+k).value=v;};
function options(k,values){const e=$('v2-'+k),old=e.value;e.replaceChildren(new Option('Tümü',''));for(const [v,l] of values)e.add(new Option(l,v));e.value=old;if(e.selectedIndex<0)e.selectedIndex=0;}
function defList(){return [['Lig',r=>r.league,k=>data.leagues?.[k]||k,k=>({league:k})],['Tahmin türü',r=>r.market,name,k=>({market:k})],['Olasılık aralığı',r=>r.band,bandName,k=>({band:k})],['Lig + tahmin türü',r=>r.league+'|'+r.market,k=>{const [l,m]=k.split('|');return (data.leagues?.[l]||l)+' · '+name(m)},k=>{const [league,market]=k.split('|');return {league,market}}],['Takım',r=>[r.home,r.away].map(t=>r.league+'|'+t),k=>k.replace('|',' · '),k=>{const [league,team]=k.split('|');return {league,team}}]];}
function go(source,filters,days=90){set('source',source);set('days',String(days));for(const k of fields.slice(2))set(k,'');for(const [k,v] of Object.entries(filters))set(k,v);renderPerformance();location.hash='basari';}
root.opusOpenPerformance=go;
const day=x=>new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Istanbul',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(x));
function renderDashboard(){const selected=new Set([...$('league').selectedOptions].map(x=>x.value)),lists=dashboardLists(data,now),visible=list=>list.filter(v=>selected.has(v.p.league));const watches=visible(lists.watches),opus=visible(lists.opus),system=visible(lists.system);
 const row=({p,c,latest,confirmed,lastAt,market,marketAt,warning})=>`<tr><td>${esc(p.leagueName||p.league)}</td><td>${esc(p.home)} – ${esc(p.away)}</td><td>${date(p.kickoffAt)}</td><td>${esc(name(c.market))}<br><small>İlk: ${esc(c.tier)} · ${date(c.createdAt||c.at||p.calculatedAt)}</small></td><td>İlk ${pct(c.p)}<br><small>${confirmed?'Güncel':'Son bilinen'} ${pct(latest.p)}${Number.isFinite(c.p)&&Number.isFinite(latest.p)?' (İlkten değişim: '+((latest.p-c.p)*100).toFixed(1)+' puan)':''}</small></td><td>${market.marketP===null?'Piyasa verisi yok':`Piyasa ${pct(market.marketP)}<br><b>Fark ${market.edge===null?'—':(market.edge>=0?'+':'')+(market.edge*100).toFixed(1)+' puan'}</b><br><small>${date(marketAt)} · Son kayıtlı referans</small>`}</td><td><b>${confirmed?esc(latest.tier):'GÜNCELLEME BEKLENİYOR'}</b><br><small>${confirmed?'':'Son karar: '+esc(latest.tier)+' · '}${date(lastAt)}</small><br>${esc(latest.reason||c.reason||'')}${warning?'<br><small>'+esc(warning)+'</small>':''}</td></tr>`;
 for(const [id,list] of [['v2-watch',watches],['v2-opus',opus],['v2-system',system]])$(id).innerHTML=list.length?list.map(row).join(''):'<tr><td colspan="7">Kayıt bulunmuyor.</td></tr>';
 $('kA').textContent=new Set(watches.map(x=>x.p.id)).size;
 $('v2-dashboard-status').textContent=data.version!=='2.0'?'V2 ilk veri güncellemesini bekliyor.':!fresh(data,now)?'Veri güncellemesi bekleniyor. '+freshnessReason(data,undefined,now)+'. Son yayın: '+date(data.updatedAt)+'. Önceki kararlar korunuyor; yeni onay olarak değerlendirilmez.':'Seçili ligler · başlamamış maçlar. İlk seçimler kilitlidir.';
 const h=$('v2-history-date');if(!h.value)h.value=day(now);const entries=lists.events.filter(e=>selected.has(e.league)&&day(e.at)===h.value).slice().reverse();
 $('v2-history').innerHTML=entries.map(e=>{const lock=lists.locked.find(r=>r.id===e.id&&r.source===e.source&&r.market===e.market);const status=lock?.status==='SETTLED'?(lock.won?'DOĞRU':'YANLIŞ'):Date.parse(e.kickoffAt)<=now?'SONUÇ BEKLENİYOR':'MAÇ BEKLENİYOR';return `<tr><td>${date(e.at)}</td><td>${esc(e.leagueName||e.league)}<br>${esc(e.home)} – ${esc(e.away)}</td><td>${e.source==='opus'?'OPUS':'Sistem'}</td><td>${esc(name(e.market))}</td><td>${esc(e.tier)} · ${pct(e.p)}</td><td>${esc(e.reason)}<br><small>${e.origin==='live'?'': 'Eski kayıt / '+esc(e.origin)}${lock?' · İlk seçim: '+status:''}</small></td></tr>`;}).join('')||'<tr><td colspan="6">Bu tarihte kayıtlı karar değişikliği yok.</td></tr>';
 const box=$('v2-cards');box.replaceChildren();for(const source of ['system','opus']){const a=filter(rows,{source,days:90,now});const last=stats(filter(rows,{source}).slice(0,10));const title=document.createElement('h4');title.textContent=(source==='system'?'Sistem':'OPUS Öneriyor')+' · Son 90 gün';box.append(title);const grid=document.createElement('div');grid.className='v2-kpis';for(const [title,fn,label,filters] of defList().slice(0,4)){const best=groups(a,fn).find(g=>g.n>=30);const b=document.createElement('button');b.className='kpi';b.textContent=title+': '+(best?`${label(best.key)} · ${pct(best.rate)} (${best.w}/${best.n})`:'Yeterli veri yok (30+)');b.disabled=!best;if(best)b.onclick=()=>go(source,filters(best.key));grid.append(b);}box.append(grid);const p=document.createElement('p');p.className='note';p.textContent=`Son 10 sonuçlanan maç: ${last.w}/${last.n}${last.n<10?' · Henüz 10 maç yok':''}`;box.append(p);}}
function rateBar(rate){return `<div class="visual-track perf-bar" role="img" aria-label="${pct(rate)}"><span style="width:${Number.isFinite(rate)?Math.max(0,Math.min(100,rate*100)):0}%"></span></div>`;}
function renderPerformance(){const f=Object.fromEntries(fields.map(k=>[k,val(k)]));f.days=Number(f.days);f.now=now;const selected=filter(rows,f),base=filter(rows,{...f,source:'',tier:''});const both=$('v2-summary');both.innerHTML=['system','opus'].map(source=>{const a=filter(base,{source}),s=stats(a),last=stats(filter(rows,{source}).slice(0,10));const waiting=waitingRows(data,{...f,source,tier:''},now), scheduled=waiting.filter(r=>r.k>now).length;return `<div class="kpi"><small>${source==='system'?'Sistem':'OPUS Öneriyor'}</small><b>${pct(s.rate)}</b>${rateBar(s.rate)}${s.w}/${s.n} doğru · ${s.n-s.w} yanlış · ${waiting.length} bekleyen<br><small>${scheduled} maç bekleniyor · ${waiting.length-scheduled} sonuç bekleniyor</small><br><small>Son 10 maç: ${last.w}/${last.n}${last.n<10?' (eksik örnek)':''}</small><br><small>Brier ${num(s.brier)} · Oranlı örnek ${s.oddsN}/${s.n} · Teorik getiri ${pct(s.roi)}</small></div>`}).join('');
 $('v2-pending').innerHTML=waitingRows(data,f,now).map(r=>`<tr><td>${date(r.kickoffAt)}</td><td>${esc(r.leagueName||r.league)} · ${esc(r.home)} – ${esc(r.away)}</td><td>${r.source==='opus'?'OPUS':'Sistem'}</td><td>${esc(name(r.market))}</td><td>${pct(r.p)}</td><td>${r.waitingStatus}</td></tr>`).join('')||'<tr><td colspan="6">Bekleyen kayıt yok.</td></tr>';
 $('v2-periods').innerHTML=[30,60,90,0].map(days=>`<tr><td>${days?days+' gün':'Tümü'}</td>${['system','opus'].map(source=>{const s=stats(filter(rows,{...f,days,source,tier:''}));return `<td>${s.w}/${s.n} · ${pct(s.rate)}${rateBar(s.rate)}</td>`}).join('')}</tr>`).join('');
 const gbox=$('v2-groups');gbox.replaceChildren();for(const [title,fn,label,filters] of defList()){const section=document.createElement('section');section.className='card';const g=groups(selected,fn);section.innerHTML=`<h3>${esc(title)}</h3><div class="table-scroll"><table><thead><tr><th>Grup</th><th>Doğru/maç</th><th>İsabet</th><th>Wilson alt sınır</th><th>Oranlı örnek / getiri</th></tr></thead><tbody>${g.slice(0,100).map((x,i)=>`<tr><td><button class="rank-link" data-i="${i}">${esc(label(x.key))}</button></td><td>${x.w}/${x.n}</td><td>${pct(x.rate)}${rateBar(x.rate)}</td><td>${pct(x.lower)}${x.n<30?' · Az veri':''}</td><td>${x.oddsN}/${x.n} · ${pct(x.roi)}</td></tr>`).join('')||'<tr><td colspan="5">Sonuçlanan kayıt yok.</td></tr>'}</tbody></table></div>`;section.querySelectorAll('button').forEach(b=>b.onclick=()=>{for(const [k,v] of Object.entries(filters(g[+b.dataset.i].key)))set(k,v);renderPerformance();});gbox.append(section);}
 $('v2-match-summary').textContent=`${selected.length} seçim · ${selected.filter(r=>r.won).length} doğru · Son 300 kayıt gösterilir.`;$('v2-matches').innerHTML=selected.slice(0,300).map(r=>`<tr><td>${date(r.kickoffAt)}</td><td>${esc(r.home)} – ${esc(r.away)}</td><td>${r.source==='opus'?'OPUS':'Sistem'} · ${esc(r.tier)}</td><td>${esc(name(r.market))}</td><td>${pct(r.p)}</td><td>${r.hg}–${r.ag} · ${r.won?'Doğru':'Yanlış'}</td></tr>`).join('')||'<tr><td colspan="6">Henüz sonuç yok.</td></tr>';}
function renderModel(){const a=data.adaptivePolicy||{};const status=a.status==='evaluated'?'Kontrollü değerlendirme tamamlandı':a.status==='insufficient'?'Yetersiz bağımsız örnek; temel model korunuyor':a.status==='fallback'?'Eğitim başarısız; güvenli temel model':'İlk veri güncellemesi bekleniyor';$('v2-model-status').textContent=`${status} · ${a.n??0} kayıt · Eğitim/Doğrulama/Test: ${a.counts?.fit??0}/${a.counts?.validation??0}/${a.counts?.holdout??0} · ${a.trainedAt||'—'}${a.lastAttemptStatus?' · Son yenileme: '+a.lastAttemptStatus+' (mevcut model korundu)':''}`;const rows=[];for(const [f,models] of Object.entries(a.descriptive||{}))for(const [m,s] of Object.entries(models))rows.push([f,m,'Betimsel',s]);for(const [f,x] of Object.entries(a.families||{}))for(const phase of ['validation','holdout'])for(const [m,s] of Object.entries(x[phase]||{}))rows.push([f,m,phase==='validation'?'Doğrulama':'Bağımsız test',s]);$('v2-model-methods').textContent=Object.entries(a.families||{}).map(([f,x])=>`${f}: Sistem ${x.system} / OPUS ${x.opus}`).join(' · ')||'Sistem: V1.7 temel model / OPUS: ham Poisson';$('v2-model-table').innerHTML=rows.map(([f,m,p,s])=>`<tr><td>${esc(f)}</td><td>${esc(m)}</td><td>${esc(p)}</td><td>${s.n}</td><td>${pct(s.accuracy)}</td><td>${num(s.logLoss)}</td><td>${num(s.brier)}</td></tr>`).join('')||'<tr><td colspan="7">Veri bekleniyor.</td></tr>';}
root.renderV2=function(d){data=d;now=Date.now();rows=collect(d.selectionLedger,now);if(!initialized){$('v2-history-date').onchange=renderDashboard;for(const k of fields)$('v2-'+k).addEventListener('change',renderPerformance);$('v2-reset').onclick=()=>{set('source','system');set('days','90');for(const k of fields.slice(2))set(k,'');renderPerformance();};initialized=true;}options('league',Object.entries(d.leagues||{}));options('team',[...new Set([...rows,...validSelections(d,now)].flatMap(r=>[r.home,r.away]))].sort().map(t=>[t,t]));renderDashboard();renderPerformance();renderModel();};
})(typeof window==='undefined'?globalThis:window);
