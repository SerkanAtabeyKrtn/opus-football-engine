(function(root){
'use strict';
const combos=['1/1','1/0','1/2','0/1','0/0','0/2','2/1','2/0','2/2'];
const focus=['1/2','2/1','1/0','2/0'];
const descriptions={'1/2':'Ev sahibi üstün → deplasman kazanır','2/1':'Deplasman üstün → ev sahibi kazanır','1/0':'Ev sahibi üstün → beraberlik','2/0':'Deplasman üstün → beraberlik'};
const pct=n=>Number.isFinite(n)?'%'+(100*n).toLocaleString('tr-TR',{minimumFractionDigits:1,maximumFractionDigits:1}):'—';
const pts=n=>Number.isFinite(n)?(n>=0?'+':'')+(100*n).toFixed(1)+' puan':'—';
const esc=x=>String(x??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dt=x=>Number.isFinite(Date.parse(x))?new Date(x).toLocaleString('tr-TR',{timeZone:'Europe/Istanbul',dateStyle:'short',timeStyle:'short'}):'—';
const valid=(rows,now=Date.now())=>{
 const locks=new Map();
 for(const r of rows||[]){
  if(r.source!=='radar'||!r.forwardTestEligible||!focus.includes(r.market)||!Number.isFinite(r.p)||r.p<0||r.p>1||!(Date.parse(r.createdAt)<Date.parse(r.kickoffAt))||Date.parse(r.createdAt)>now)continue;
  const k=[r.league,r.id].join('|');
  if(!locks.has(k)||Date.parse(r.createdAt)<Date.parse(locks.get(k).createdAt))locks.set(k,r);
 }
 return [...locks.values()];
};
const band=r=>Math.min(95,Math.floor(r.p*20)*5);
const settled=(rows,now=Date.now())=>valid(rows,now).filter(r=>r.status==='SETTLED'&&typeof r.won==='boolean'&&Date.parse(r.kickoffAt)<=Date.parse(r.settledAt)&&Date.parse(r.settledAt)<=now).sort((a,b)=>Date.parse(b.kickoffAt)-Date.parse(a.kickoffAt));
const stats=rows=>{const n=rows.length,w=rows.filter(r=>r.won).length;return {n,w,rate:n?w/n:null,mean:n?rows.reduce((s,r)=>s+r.p,0)/n:null,brier:n?rows.reduce((s,r)=>s+(r.p-Number(r.won))**2,0)/n:null};};
const filter=(rows,f={})=>rows.filter(r=>(!f.league||r.league===f.league)&&(!f.team||r.home===f.team||r.away===f.team)&&(!f.market||r.market===f.market)&&(f.band==null||band(r)===f.band)&&(!f.days||Date.parse(r.kickoffAt)>=f.now-f.days*86400000));
const histRate=(r,k)=>r?.n>0&&Number.isFinite(r.counts?.[k])?r.counts[k]/r.n:null;
const focusRate=r=>r?.n>0?focus.reduce((sum,k)=>sum+(Number.isFinite(r.counts?.[k])?r.counts[k]:0),0)/r.n:null;
const leagueName=x=>String(x.leagueName||x.league||'');
const leagueOrder=(a,b)=>leagueName(a).localeCompare(leagueName(b),'tr')||String(a.league).localeCompare(String(b.league));
// Rank each column against ALL leagues, even if a league filter is active.
// Compare count / total exactly rather than rounded percentages; tied rates share rank.
function leagueLeaders(leagues,k){
 const rows=leagues.filter(x=>histRate(x,k)!==null&&histRate(x,k)>0)
   .slice().sort((a,b)=>b.counts[k]*a.n-a.counts[k]*b.n||leagueOrder(a,b));
 let rank=0,prev=null;
 return rows.map((x,i)=>{
  if(!prev||x.counts[k]*prev.n!==prev.counts[k]*x.n)rank=i+1;
  prev=x;
  return {...x,rank,rate:histRate(x,k)};
 }).filter(x=>x.rank<=3);
}
const rankMark=(rank)=>rank? `<span class="radar-rank radar-rank-${rank}" aria-label="${rank}. sırada" title="Tüm ligler arasında ${rank}. sırada">${rank===1?'★':rank}</span>`:'';

const ranking=(rows,fn)=>{const groups=new Map();for(const r of rows)for(const k of new Set([].concat(fn(r)))){if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r);}return [...groups].map(([key,rs])=>({key,...stats(rs)})).sort((a,b)=>b.n-a.n||b.w-a.w);};
const api={valid,settled,stats,filter,band,histRate,ranking,focusRate,leagueLeaders};if(typeof module!=='undefined')module.exports=api;if(!root.document)return;
const $=id=>document.getElementById(id);
let data=null, now=Date.now(), initialized=false;
const bar=(p)=>`<div class="visual-track" role="img" aria-label="${pct(p)}"><span style="width:${Number.isFinite(p)?Math.min(100,Math.max(0,p*100)):0}%"></span></div>`;
function options(id,values,first='Tümü'){
 const el=$(id),old=el.value;el.replaceChildren(new Option(first,''));for(const [k,v] of values)el.add(new Option(v,k));el.value=old;if(el.selectedIndex<0)el.selectedIndex=0;
}
function state(r){
 if(r.status==='SETTLED')return r.won?'DOĞRU':'YANLIŞ';
 if(Date.parse(r.kickoffAt)<=now)return 'SONUÇ BEKLENİYOR';
 const rr=data.surpriseRadar,age=now-Date.parse(rr.updatedAt);
 if(!Number.isFinite(age)||age<0||age>2*(data.refreshIntervalMinutes||30)*60000||rr.fixtureStale||rr.staleLeagues?.includes(r.league))return 'GÜNCELLEME BEKLENİYOR';
 const c=rr.checks?.[r.id];
 if(!c||c.state==='unreliable')return 'SON KAYIT · GÜNCEL KONTROL YOK';
 if(c.state!=='candidate'||c.market!==r.market)return 'İLK İZLEME · SON SİNYAL DEĞİŞTİ';
 return 'SÜRPRİZ İZLEME';
}
function renderRadar(){
 const r=data?.surpriseRadar;
 if(!r){$('radar-health').textContent=data.surpriseRadarError||'V2.2 ilk veri güncellemesi bekleniyor. Geçmiş veriler otomatik işlenecek.';return;}
 const h=r.historical||{},c=r.coverage||{},rows=valid(r.records,now),up=rows.filter(x=>x.status==='PENDING'&&Date.parse(x.kickoffAt)>now);
 $('radar-health').textContent=(data.surpriseRadarError?data.surpriseRadarError+' · ':'')+`Son tarama: ${dt(r.updatedAt)} · ${c.eligible??0} fikstür · ${c.evaluated??0} hesaplandı · ${c.qualified??0} sinyal · ${c.insufficient??0} yetersiz veri · ${c.unreliable??0} kaynak sorunu.`;
 const league=$('radar-league').value,market=$('radar-combo').value;
 const candidates=up.filter(x=>(!league||x.league===league)&&(!market||x.market===market)).sort((a,b)=>Date.parse(a.kickoffAt)-Date.parse(b.kickoffAt));
 $('radar-active').innerHTML=candidates.map(x=>{const curr=r.checks?.[x.id],st=state(x);return `<article class="home-match"><div class="note">${esc(x.leagueName)} · ${dt(x.kickoffAt)}</div><h3>${esc(x.home)} – ${esc(x.away)}</h3><div class="home-pick changed"><div class="home-pick-head"><strong>İY/MS ${esc(x.market)}</strong><span class="home-badge">${esc(st)}</span></div><div class="home-pick-metrics"><span class="home-prob">${pct(x.p)}</span><span>Lig referansı ${pct(x.leagueP)}<br><b>${pts(x.edge)}</b></span></div>${bar(x.p)}<div class="note">${esc(descriptions[x.market])} · İlk kayıt: ${dt(x.createdAt)}<br>${st==='SÜRPRİZ İZLEME'&&curr?.market===x.market?'Son tahmin: '+pct(curr.p)+' · ':''}Lig ${x.leagueN} maç · Ev ${x.homeN} / deplasman ${x.awayN} maç</div><details><summary>Analiz gerekçesi</summary><p>${esc(x.reason)}</p><p>Takım frekans modeli ${pct(x.empiricalP)} · Yarı bazlı gol modeli ${pct(x.poissonP)} · Ağırlıksız lig oranı ${pct(x.historicalP)}. Piyasa farkı / oran: veri yok.</p></details></div></article>`;}).join('')||'<div class="home-empty">Seçilen kapsamda başlamamış kayıtlı sürpriz izleme adayı yok. Sinyal yoksa maç zorlanmaz.</div>';
 $('radar-history-scope').textContent=`${h.n??0} tamamlanmış maç · ${h.firstDate||'—'} – ${h.lastDate||'—'}. Dokuz İY/MS kombinasyonunun gözlenen oranı; tahmin isabeti değildir.`;
 const allLeagues=(h.leagues||[]).filter(x=>x.n>0);
 const leaders=new Map(combos.map(k=>[k,leagueLeaders(allLeagues,k)]));
 const rankFor=(x,k)=>leaders.get(k)?.find(v=>v.league===x.league)?.rank;
 const leagues=allLeagues.filter(x=>!league||x.league===league).sort(market?(a,b)=>(histRate(b,market)??-1)-(histRate(a,market)??-1)||leagueOrder(a,b):leagueOrder);
 const chart=$('radar-league-chart');
 if(market){
  $('radar-chart-title').textContent='Lig dağılımı · '+market;
  const max=Math.max(.01,...leagues.map(x=>histRate(x,market)||0));
  chart.innerHTML=leagues.map(x=>`<div class="radar-chart-row"><span>${rankMark(rankFor(x,market))}${esc(leagueName(x))}</span><div class="visual-track"><span style="width:${100*(histRate(x,market)||0)/max}%"></span></div><b>${pct(histRate(x,market))}</b><small>${x.counts[market]??'—'}/${x.n}</small></div>`).join('')||'<p class="note">Veri yok.</p>';
 }else if(league){
  $('radar-chart-title').textContent='Tüm kombinasyonlar · '+(leagues[0]?leagueName(leagues[0]):data.leagues?.[league]||league);
  const x=leagues[0],max=Math.max(.01,...combos.map(k=>histRate(x,k)||0));
  chart.innerHTML=x?combos.map(k=>`<div class="radar-chart-row"><span>${rankMark(rankFor(x,k))}${esc(k)}</span><div class="visual-track"><span style="width:${100*(histRate(x,k)||0)/max}%"></span></div><b>${pct(histRate(x,k))}</b><small>${x.counts[k]??'—'}/${x.n}</small></div>`).join(''):'<p class="note">Veri yok.</p>';
 }else{
  $('radar-chart-title').textContent='Tüm kombinasyonlar · Öne çıkan ligler';
  chart.innerHTML=allLeagues.length?`<div class="radar-overview">${combos.map(k=>{
   const ranked=leaders.get(k),max=Math.max(.01,...ranked.map(x=>x.rate));
   return `<article class="radar-overview-card" data-combination="${esc(k)}"><h5>İY/MS ${esc(k)}</h5>${ranked.map(x=>`<div class="radar-overview-line"><span>${rankMark(x.rank)}${esc(leagueName(x))}</span><b>${pct(x.rate)}</b><div class="visual-track" role="img" aria-label="${pct(x.rate)}"><span style="width:${100*x.rate/max}%"></span></div></div>`).join('')||'<p class="note">Gerçekleşen sonuç yok.</p>'}</article>`;
  }).join('')}</div>`:'<p class="note">Veri yok.</p>';
 }
 $('radar-leagues').innerHTML=leagues.map(x=>`<tr><td>${esc(leagueName(x))}</td><td>${x.n}</td>${combos.map(k=>{
  const rank=rankFor(x,k);
  return `<td class="${rank?'radar-highlight radar-highlight-'+rank:''}">${rank?`<strong>${rankMark(rank)}${pct(histRate(x,k))}</strong>`:pct(histRate(x,k))}<br><small>${x.counts[k]??'—'}</small></td>`;
 }).join('')}</tr>`).join('')||'<tr><td colspan="11">Veri yok.</td></tr>';
 const q=$('radar-team-search').value.toLocaleLowerCase('tr-TR').trim(),role=$('radar-role').value,teamRate=x=>market?histRate(x,market):focusRate(x);
 const teams=(h.teams||[]).filter(x=>(!league||x.league===league)&&(!q||x.team.toLocaleLowerCase('tr-TR').includes(q))).map(x=>({...x,view:role==='all'?x:x[role]})).filter(x=>x.view?.n>= (q?1:20)).sort((a,b)=>(teamRate(b.view)??-1)-(teamRate(a.view)??-1)||b.view.n-a.view.n||a.team.localeCompare(b.team,'tr'));
 $('radar-teams-count').textContent=`${teams.length} takım · ${q?'Arama sonuçları':'En az 20 maç; ilk 100 gösteriliyor'} · Sıralama: ${market?market+' gerçekleşme oranı':'1/0 + 1/2 + 2/1 + 2/0 toplam oranı'}`;
 $('radar-teams').innerHTML=teams.slice(0,100).map(x=>`<tr><td>${esc(x.team)}<br><small>${esc(data.leagues?.[x.league]||x.league)}</small></td><td>${x.view.n}</td>${combos.map(k=>`<td>${pct(histRate(x.view,k))}<br><small>${x.view.counts[k]}</small></td>`).join('')}</tr>`).join('')||'<tr><td colspan="11">Takım verisi yok.</td></tr>';
}
function renderPerformance(){
 const r=data?.surpriseRadar;
 if(!r){$('radar-performance-body').innerHTML='<p class="note">İlk V2.2 veri güncellemesi bekleniyor.</p>';return;}
 const all=valid(r.records,now),done=settled(r.records,now),f={league:$('radar-perf-league').value,team:$('radar-perf-team').value,market:$('radar-perf-market').value,band:$('radar-perf-band').value===''?null:Number($('radar-perf-band').value),days:Number($('radar-perf-days').value),now};
 const selected=filter(done,f),s=stats(selected),last=filter(done,{...f,days:0}).slice(0,10),ls=stats(last);
 const pending=filter(all.filter(x=>x.status==='PENDING'),f);
 const periods=[30,60,90,0].map(days=>{const z=stats(filter(done,{...f,days}));return `<tr><td>${days?days+' gün':'Tümü'}</td><td>${z.w}/${z.n}</td><td>${pct(z.rate)}${bar(z.rate)}</td></tr>`;}).join('');
 const tables=[['Lig',x=>x.league,k=>data.leagues?.[k]||k],['İY/MS kombinasyonu',x=>x.market,k=>k],['Olasılık aralığı',x=>band(x),k=>`%${k}–${+k+5}`],['Takım',x=>[x.home,x.away].map(t=>x.league+' · '+t),k=>k]].map(([title,fn,label])=>`<section class="card"><h4>${title}</h4><div class="table-scroll"><table><thead><tr><th>Grup</th><th>Doğru / maç</th><th>İsabet</th></tr></thead><tbody>${ranking(selected,fn).slice(0,100).map(x=>`<tr><td>${esc(label(x.key))}</td><td>${x.w}/${x.n}${x.n<30?' · Az veri':''}</td><td>${pct(x.rate)}${bar(x.rate)}</td></tr>`).join('')||'<tr><td colspan="3">Sonuç yok.</td></tr>'}</tbody></table></div></section>`).join('');
 const log=[...pending,...selected].slice(0,300).map(x=>`<tr><td>${dt(x.kickoffAt)}</td><td>${esc(x.home)} – ${esc(x.away)}<br><small>${esc(x.leagueName)}</small></td><td>${esc(x.market)} · ${pct(x.p)}</td><td>${x.status==='SETTLED'?`${esc(x.actual)} · İY ${x.htHome}–${x.htAway} / MS ${x.ftHome}–${x.ftAway}`:'—'}</td><td>${esc(state(x))}</td></tr>`).join('');
 $('radar-performance-body').innerHTML=`<div class="v2-summary"><div class="kpi"><small>İsabet</small><b>${pct(s.rate)}</b>${bar(s.rate)}${s.w}/${s.n} doğru · ${s.n-s.w} yanlış<br><small>${pending.filter(x=>Date.parse(x.kickoffAt)>now).length} maç bekleniyor · ${pending.filter(x=>Date.parse(x.kickoffAt)<=now).length} sonuç bekleniyor</small></div><div class="kpi"><small>Son 10 sonuçlanan izleme</small><b>${ls.w}/${ls.n}</b>${bar(ls.rate)}<div class="visual-ten">${last.map(x=>`<span class="${x.won?'win':'loss'}">${x.won?'✓':'×'}</span>`).join('')}</div><small>Ortalama tahmin ${pct(s.mean)} · Brier ${s.brier===null?'—':s.brier.toFixed(3)} · Kârlılık: oran verisi yok</small></div></div><h3>Dönem karşılaştırması</h3><div class="table-scroll"><table><thead><tr><th>Dönem</th><th>Doğru / maç</th><th>İsabet</th></tr></thead><tbody>${periods}</tbody></table></div><div class="v2-groups">${tables}</div><h3>İlk izleme kayıtları</h3><div class="table-scroll"><table><thead><tr><th>Başlama</th><th>Maç</th><th>Tahmin</th><th>Gerçek sonuç</th><th>Durum</th></tr></thead><tbody>${log||'<tr><td colspan="5">Henüz canlı kayıt yok.</td></tr>'}</tbody></table></div>`;
}
root.renderSurpriseRadar=function(d){
 data=d;now=Date.now();if(!initialized){
  ['radar-league','radar-combo','radar-role','radar-team-search'].forEach(x=>$(x).addEventListener(x==='radar-team-search'?'input':'change',renderRadar));
  ['radar-perf-league','radar-perf-team','radar-perf-market','radar-perf-band','radar-perf-days'].forEach(x=>$(x).addEventListener('change',renderPerformance));
  $('radar-success-link').onclick=()=>{location.hash='basari';setTimeout(()=>$('radar-performance').scrollIntoView(),100);};
  initialized=true;
 }
 const leagues=Object.entries(d.leagues||{});options('radar-league',leagues,'Tüm ligler');options('radar-perf-league',leagues);
 const teams=[...new Set((d.surpriseRadar?.records||[]).flatMap(x=>[x.home,x.away]))].sort();options('radar-perf-team',teams.map(x=>[x,x]));
 renderRadar();renderPerformance();
};
})(typeof window==='undefined'?globalThis:window);
