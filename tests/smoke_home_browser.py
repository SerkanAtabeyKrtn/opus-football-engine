"""Presentation test with synthetic timestamps/records. No production writes."""
import json,re,shutil
from pathlib import Path
from datetime import datetime,timezone,timedelta
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
d=json.loads((ROOT/'data/dashboard.json').read_text());now=datetime.now(timezone.utc)
iso=lambda x:x.isoformat();start=iso(now+timedelta(hours=5));created=iso(now-timedelta(minutes=15));published=iso(now-timedelta(minutes=5))
base=dict(id='home-test',league='E1',leagueName='Championship',home='Test Ev',away='Test Dep',kickoffAt=start,createdAt=created,modelVersion='2.0',forwardTestEligible=True,status='PENDING',p=.65,market='O25',tier='İZLEME',source='system',marketP=.5,referenceOdds=2)
original=d['predictions'][0];p={**original,**base,'calculatedAt':published,'sourceReliable':True,'decision':{'tier':'PAS'},'candidates':[{'market':'O25','p':.65,'tier':'İZLEME','marketP':.5},{'market':'BTTS_YES','p':.58,'tier':'İZLEME'}],'opus':{'market':'O25','p':.7,'tier':'OPUS','marketP':.5},'opusModel':{'O25':.7}}
d.update(version='2.0',updatedAt=published,refreshIntervalMinutes=30,freshness={'fixtureStale':False},predictions=[p],selectionLedger=[base,{**base,'source':'opus','tier':'OPUS','p':.7}],decisionHistory=[{**base,'at':created},{**base,'at':created,'market':'BTTS_YES','p':.58},{**base,'at':created,'source':'opus','tier':'OPUS','p':.7}])
for i in range(35):
 k=now-timedelta(days=i+1)+timedelta(hours=1)
 for source in ('system','opus'):
  d['selectionLedger'].append({**base,'id':f'test-{i}','home':f'Ev {i}','source':source,'tier':'OPUS' if source=='opus' else 'İZLEME','kickoffAt':iso(k),'createdAt':iso(k-timedelta(hours=1)),'settledAt':iso(k+timedelta(hours=2)),'status':'SETTLED','won':i%3!=0,'hg':2,'ag':1})
html=(ROOT/'index.html').read_text();scripts=re.findall(r'<script src="([^"]+)"></script>',html);archive={'predictions':[]}
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=shutil.which('chromium') or None,args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(5000);errors=[];page.on('pageerror',lambda e:(errors.append(str(e)),print('PAGE ERROR',e,flush=True)))
 print('page ready',flush=True);page.set_content(re.sub(r'<script src="[^"]+"></script>','',html));print('content ready',flush=True);page.evaluate('([d,a])=>{window.fetch=async u=>({ok:true,json:async()=>String(u).includes("forecast-ledger")?a:d})}',[d,archive]);
 for src in scripts:
  print('script',src,flush=True);page.add_script_tag(content=(ROOT/src.split('?')[0]).read_text())
 print('waiting cards',flush=True);page.wait_for_selector('#home-matches article');assert page.locator('#home-matches article').count()==1;assert page.locator('#home-matches .home-pick').count()==3;assert '+15.0 puan' in page.locator('#home-matches').inner_text();assert 'Piyasa verisi yok' in page.locator('#home-matches').inner_text();assert not page.locator('#diagnostics-view').is_visible();assert 'Son 10:' in page.locator('#home-summary').inner_text();assert page.locator('#home-summary button:enabled').count()==8
 assert page.locator('#home-summary .visual-ring').count()==2;assert page.locator('#home-summary .visual-ten span').count()==20;assert 'Ortak maç: 35' in page.locator('#home-overlap').inner_text();page.select_option('#home-perf-source','opus');assert page.locator('#home-summary .visual-ring').count()==1;page.select_option('#home-perf-days','30');assert 'Ortak maç: 30' in page.locator('#home-overlap').inner_text();page.select_option('#home-perf-source','all');page.select_option('#home-perf-days','90');page.select_option('#home-source','opus');assert page.locator('#home-matches .home-pick').count()==1;page.select_option('#home-source','all');page.select_option('#home-league','SP2');assert page.locator('#home-matches article').count()==0;page.select_option('#home-league','')
 page.locator('#home-summary button:enabled').first.click();page.wait_for_function("location.hash==='#basari'");assert page.locator('#v2-league').input_value()=='E1';assert page.locator('#v2-summary .visual-track').count()==2;assert page.locator('#v2-periods .visual-track').count()==8
 for w in (390,360):
  page.set_viewport_size({'width':w,'height':844})
  for nav in ('predictions','performance','history','diagnostics','quality'):
   page.locator('#view-'+nav).click();page.wait_for_timeout(100);size=page.evaluate('({w:innerWidth,s:document.documentElement.scrollWidth})');assert size['s']<=size['w']+1,(w,nav,size)
 page.locator('#view-history').click();page.select_option('#home-ledger-source','opus');page.select_option('#home-ledger-status','scheduled');assert page.locator('#home-ledger-rows article').count()==1
 page.locator('#view-predictions').click();d['updatedAt']=iso(now-timedelta(minutes=66));print('content ready',flush=True);page.evaluate('([d,a])=>{window.fetch=async u=>({ok:true,json:async()=>String(u).includes("forecast-ledger")?a:d})}',[d,archive]);page.locator('#home-refresh').click();page.wait_for_function("document.querySelector('#home-health').textContent.includes('66 dakika')");assert page.locator('#home-matches .home-pick').count()==3;assert 'Güncelleme bekleniyor' in page.locator('#home-matches').inner_text();assert not errors,errors
 print('PASS: desktop, 390px, 360px; 5 views, grouping, filters, market, performance graphs, period & source filters, overlap, ledger, stale data, no page errors')
 b.close()
