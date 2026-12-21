const assert=require('node:assert/strict'),a=require('../surprise-radar.js');
const now=Date.parse('2026-12-07T12:00:00Z'),base={id:'1',source:'radar',league:'E0',home:'A',away:'B',market:'1/2',p:.067,forwardTestEligible:true,createdAt:'2026-12-01T01:00:00Z',kickoffAt:'2026-12-01T18:00:00Z',settledAt:'2026-12-01T21:00:00Z',status:'SETTLED',won:false};
assert.equal(a.valid([base,{...base,p:.9,createdAt:'2026-12-01T02:00:00Z'}],now)[0].p,.067);
assert.equal(a.valid([{...base,createdAt:base.kickoffAt}],now).length,0);
assert.equal(a.valid([{...base,source:'system'}],now).length,0);
assert.equal(a.settled([{...base,settledAt:'2026-12-08T12:00:00Z'}],now).length,0);
assert.equal(a.settled([{...base,status:'PENDING'}],now).length,0);
assert.equal(a.stats([]).rate,null);
assert.equal(a.stats([base,{...base,won:true}]).rate,.5);
assert.equal(a.band(base),5);
assert.equal(a.filter([base],{league:'E0',market:'1/2',team:'B',band:5,days:30,now}).length,1);
assert.equal(a.filter([base],{band:10}).length,0);
assert.equal(a.histRate({n:100,counts:{'1/2':3}},'1/2'),.03);
assert.equal(a.ranking([base],x=>[x.home,x.away]).length,2);
console.log('PASS: 12 radar JS assertions');
// DOM contract smoke (no layout engine): exercise rendering, filters and stale locks.
const fs=require('fs'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../index.html'),'utf-8');
const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
assert.equal(new Set(ids).size,ids.length,'Duplicate HTML ids');
class El{
 constructor(){this.value='';this.innerHTML='';this.textContent='';this.options=[];this.selectedIndex=0;this.handlers={};}
 replaceChildren(...opts){this.options=opts;this.value='';}
 add(o){this.options.push(o);}
 addEventListener(k,fn){this.handlers[k]=fn;}
}
const elements=new Map(ids.map(k=>[k,new El()]));
global.document={getElementById:k=>{assert.ok(elements.has(k),'Missing element '+k);return elements.get(k);}};
global.Option=function(label,value){this.label=label;this.value=value;};
delete require.cache[require.resolve('../surprise-radar.js')];require('../surprise-radar.js');
const el=k=>elements.get(k);
const clock=Date.now(),stamp=x=>new Date(x).toISOString();
const pending={...base,id:'live',market:'2/1',p:.05,leagueP:.03,edge:.02,leagueN:100,homeN:10,awayN:10,createdAt:stamp(clock-60000),kickoffAt:stamp(clock+3600000),status:'PENDING'};
const past={...base,id:'past',kickoffAt:stamp(clock-86400000),createdAt:stamp(clock-90000000),settledAt:stamp(clock-80000000),actual:'1/1',htHome:1,htAway:0,ftHome:2,ftAway:0};
const counts=Object.fromEntries(['1/1','1/0','1/2','0/1','0/0','0/2','2/1','2/0','2/2'].map(x=>[x,x==='1/2'?3:x==='1/1'?97:0]));
const d={leagues:{E0:'Premier League'},updatedAt:stamp(clock),surpriseRadar:{updatedAt:stamp(clock),coverage:{eligible:1,evaluated:1,qualified:1},checks:{live:{state:'candidate',market:'2/1',p:.05}},historical:{n:100,firstDate:'2025-01-01',lastDate:'2026-01-01',leagues:[{league:'E0',leagueName:'Premier League',n:100,counts}],teams:[{league:'E0',team:'A',n:100,counts,home:{n:100,counts},away:{n:0,counts:{}}}]},records:[pending,past]}};
el('radar-role').value='all';el('radar-perf-days').value='90';
global.renderSurpriseRadar(d);
assert.match(el('radar-active').innerHTML,/İY\/MS 2\/1/);
assert.match(el('radar-leagues').innerHTML,/Premier League/);
assert.match(el('radar-performance-body').innerHTML,/YANLIŞ/);
assert.match(el('radar-history-scope').textContent,/100 tamamlanmış maç/);
d.surpriseRadar.checks.live={state:'noSignal'};global.renderSurpriseRadar(d);
assert.match(el('radar-active').innerHTML,/İLK İZLEME · SON SİNYAL DEĞİŞTİ/);
d.surpriseRadar.fixtureStale=true;global.renderSurpriseRadar(d);
assert.match(el('radar-active').innerHTML,/GÜNCELLEME BEKLENİYOR/);
el('radar-combo').value='1/2';el('radar-combo').handlers.change();
assert.match(el('radar-active').innerHTML,/aday[ı] yok/);
el('radar-perf-market').value='2/0';el('radar-perf-market').handlers.change();
assert.match(el('radar-performance-body').innerHTML,/Henüz canlı kayıt yok/);
console.log('PASS: DOM contract, unique IDs, rendering, historical stats, filters and stale/change retention');
