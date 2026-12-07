"""Optional Chromium UI smoke. Requires playwright + Chromium; test data never published.
Run: python tests/smoke_snapshot.py /tmp/opus-dashboard.json; python tests/smoke_browser.py /tmp/opus-dashboard.json
"""
import json,sys,shutil
from pathlib import Path
from datetime import datetime,timezone,timedelta
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]

def main():
    d=json.loads(Path(sys.argv[1]).read_text());now=datetime.now(timezone.utc)
    d['updatedAt']=now.isoformat();d['selectionLedger']=[r for r in d.get('selectionLedger',[]) if r['status']=='PENDING']
    for i in range(40):
        start=now-timedelta(days=i+1);created=start-timedelta(hours=1);settled=start+timedelta(hours=3)
        for source in ('system','opus'):
            d['selectionLedger'].append(dict(id=f'synthetic-{i}',source=source,league='E1',leagueName='Championship',home='Test A'+str(i),away='Test B',date=start.date().isoformat(),createdAt=created.isoformat(),kickoffAt=start.isoformat(),settledAt=settled.isoformat(),status='SETTLED',forwardTestEligible=True,modelVersion='2.0',tier='İZLEME' if source=='system' else 'OPUS',market='O25',p=.65,won=i%3!=0,hg=2,ag=1,referenceOdds=2))
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=shutil.which('chromium') or None,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        import re
        html=(ROOT/'index.html').read_text();scripts=re.findall(r'<script src="([^"]+)"></script>',html)
        page.set_content(re.sub(r'<script src="[^"]+"></script>','',html))
        archive=json.loads((ROOT/'data/forecast-ledger.json').read_text())
        page.evaluate("""([dashboard,archive])=>{window.fetch=async(url)=>({ok:true,json:async()=>String(url).includes('forecast-ledger')?archive:dashboard});}""",[d,archive])
        for src in scripts:page.add_script_tag(content=(ROOT/src.split('?')[0]).read_text())
        page.wait_for_selector('#v2-cards button');assert page.locator('#v2-cards button:enabled').count()==8
        assert 'PAS' not in page.locator('#v2-watch').inner_text();page.locator('#v2-cards button').first.click();page.wait_for_function("location.hash==='#basari'");assert page.locator('#v2-league').input_value()=='E1';assert '40 seçim' in page.locator('#v2-match-summary').inner_text();assert 'Son 10 maç: 6/10' in page.locator('#v2-summary').inner_text();page.select_option('#v2-source','opus');assert '40 seçim' in page.locator('#v2-match-summary').inner_text();page.select_option('#v2-days','30');assert '29 seçim' in page.locator('#v2-match-summary').inner_text() or '30 seçim' in page.locator('#v2-match-summary').inner_text();page.locator('#view-quality').click();assert 'Yetersiz bağımsız' in page.locator('#v2-model-status').inner_text()
        for width in (390,360):
            page.set_viewport_size({'width':width,'height':844})
            for nav in ('predictions','performance','quality'):
                page.locator('#view-'+nav).click();page.wait_for_timeout(100);size=page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert size['scroll']<=size['width']+1,(nav,width,size)
        page.locator('#view-predictions').click()
        if any(r['status']=='PENDING' and r['league'] in ('SP2','T1') for r in d['selectionLedger']):
            count=page.locator('#v2-system tr').count();assert count>0
            d['updatedAt']=(now-timedelta(minutes=66)).isoformat()
            page.evaluate("""([dashboard,archive])=>{window.fetch=async(url)=>({ok:true,json:async()=>String(url).includes('forecast-ledger')?archive:dashboard});}""",[d,archive]);page.locator('#refresh').click()
            page.wait_for_function("document.querySelector('#v2-dashboard-status').textContent.includes('bekleniyor')")
            assert page.locator('#v2-system tr').count()==count
            assert 'GÜNCELLEME BEKLENİYOR' in page.locator('#v2-system').inner_text()
            assert 'GÜNCELLEME BEKLENİYOR' in page.locator('#v2-watch').inner_text()
            assert 'GÜNCELLEME BEKLENİYOR' in page.locator('#v2-opus').inner_text()
            assert 'İZLEME' in page.locator('#v2-history').inner_text()
            print('BROWSER PASS: 66-minute stale data retains watch, system and OPUS; history visible')
        assert not errors,errors;print('BROWSER PASS: desktop, 390px and 360px; card click, source/date filters, last 10, model state, no page errors or horizontal page overflow')
        browser.close()
if __name__=='__main__':main()
