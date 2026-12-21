"""Complete update orchestration in an isolated data directory; sources mocked, no network."""
import sys,json,copy,unittest,tempfile
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import update,engine,adaptive
from lifecycle import iso
from test_adaptive import PROBS
from test_surprise_radar import history as radar_history, NOW as RADAR_NOW
from engine import parse_date

class Integration(unittest.TestCase):
    def test_update_lock_settle_stale_and_preserve_history(self):
        now=datetime.now(timezone.utc);start=now+timedelta(days=1); day=start.date().isoformat()
        f={'Div':'E0','Date':day,'Time':'15:00','HomeTeam':'A','AwayTeam':'B','kickoffAt':iso(start)}
        pr={'ok':True,'strengths':{'nH':12,'nA':12,'lambdaH':1.8,'lambdaA':1.2,'reliability':.9},'model':{**PROBS,'scores':[{'score':'2-1','p':.15}]},'rawModel':PROBS.copy(),'market':{},'decision':{'candidates':[dict(market=k,p=v,tier='PAS',score=0,marketP=None,referenceOdds=None,evidence={'eligible':False}) for k,v in PROBS.items()]},'context':{'availability':{'xg':False}},'modelId':'base'}
        report={'version':'1.7','gates':{},'families':{},'counts':{'fit':0,'selection':0,'test':0},'limitations':[]};artifact={'report':report}
        class FakeClock(datetime):
            current=None
            @classmethod
            def now(cls,tz=None):return cls.current
        FakeClock.current=now
        class Client:
            def __init__(self,*a,**kw):self.log=[]
        with tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
            d=Path(tmp)/'data';d.mkdir();raw=Path(tmp)/'raw';raw.mkdir()
            original={'predictions':[],'updatedAt':'old'};(d/'ledger.json').write_text(json.dumps(original));(d/'forecast-ledger.json').write_text(json.dumps(original));(d/'context-ledger.json').write_text(json.dumps(original))
            for name,val in [('DATA',d),('RAW',raw),('datetime',FakeClock),('ensure_model',lambda *a:artifact),('calibrated_predict',lambda *a:copy.deepcopy(pr))]:stack.enter_context(patch.object(update,name,val))
            past=radar_history()['E0']
            for row in past:
                row['Date']=(parse_date(row['Date'])+(now-RADAR_NOW)).strftime('%d/%m/%Y')
            fetch=stack.enter_context(patch.object(update,'fetch_cached',side_effect=lambda url,key,log:(past if key=='2627_E0' else [],False)))
            radar=lambda:json.loads((d/'surprise-ledger.json').read_text())['predictions']
            ff=stack.enter_context(patch.object(update,'fetch_fixtures',return_value=([f,f],False,'mock',[])))
            stack.enter_context(patch.object(update,'backup_fixtures',return_value=([],{})))
            for name,val in [('Client',Client),('fetch_xg',lambda *a:{}),('attach_xg',lambda *a:0),('collect_context',lambda *a:{})]:stack.enter_context(patch.object(update.external_data,name,val))
            stack.enter_context(patch.object(update.external_data,'register_context',lambda *a:None))
            # stale source must not lock either mechanism or show watch rows
            ff.return_value=([f],True,'mock stale',[]);update.main();sel=lambda:json.loads((d/'selection-ledger.json').read_text())['predictions'];fore=lambda:json.loads((d/'forecast-ledger.json').read_text())['predictions'];dash=lambda:json.loads((d/'dashboard.json').read_text());self.assertEqual(sel(),[]);self.assertEqual(fore(),[]);self.assertEqual(dash()['monitoring'],[]);self.assertEqual(radar(),[]);self.assertEqual(dash()['surpriseRadar']['historical']['n'],140)
            ff.return_value=([f,f],False,'mock',[]);update.main();first=sel();self.assertEqual(len(first),2);self.assertEqual(len(fore()),1);self.assertEqual(len(dash()['predictions']),1);self.assertEqual({x['source'] for x in first},{'system','opus'});self.assertTrue(all(c['tier']=='İZLEME' for m in dash()['monitoring'] for c in m['candidates']));self.assertEqual(len(radar()),1);self.assertEqual(radar()[0]['market'],'1/0');first_radar=radar()
            update.main();self.assertEqual(sel(),first);self.assertEqual(len(fore()),1);self.assertEqual(radar(),first_radar)
            journal=lambda:json.loads((d/'decision-history.json').read_text())['predictions']
            before=journal();self.assertTrue(any(e['source']=='opus' for e in before));self.assertTrue(any(e['tier']=='İZLEME' for e in before))
            FakeClock.current=now+timedelta(minutes=30);ff.return_value=([f],True,'mock stale',[]);update.main();self.assertEqual(journal(),before);self.assertEqual(sel(),first);self.assertFalse(dash()['predictions'][0]['sourceReliable']);self.assertEqual(radar(),first_radar)
            FakeClock.current=now+timedelta(minutes=60);ff.return_value=([f],False,'mock',[]);pr['strengths']['nH']=2;update.main();self.assertTrue(any(e['tier']=='PAS' for e in journal()));self.assertEqual(sel(),first);self.assertEqual(dash()['decisionHistory'],journal())
            FakeClock.current=start+timedelta(hours=4);ff.return_value=([f],False,'mock',[])
            result={**f,'FTHG':2,'FTAG':1,'HTHG':1,'HTAG':0};fetch.side_effect=lambda url,key,log:(past+[result] if key=='2627_E0' else [],False)
            update.main();self.assertEqual(len(sel()),2);self.assertTrue(all(r['status']=='SETTLED' for r in sel()));self.assertEqual(len(fore()),1);self.assertEqual(fore()[0]['status'],'SETTLED');self.assertEqual(dash()['predictions'],[]);self.assertEqual([r['p'] for r in sel()],[r['p'] for r in first]);self.assertEqual(json.loads((d/'ledger.json').read_text())['predictions'],[]);self.assertEqual(radar()[0]['status'],'SETTLED');self.assertEqual(radar()[0]['actual'],'1/1');self.assertFalse(radar()[0]['won']);self.assertEqual(radar()[0]['p'],first_radar[0]['p'])
            # Radar corruption must not erase its ledger or stop the core dashboard.
            (d/'surprise-ledger.json').write_text('corrupt');update.main();self.assertEqual((d/'surprise-ledger.json').read_text(),'corrupt');self.assertIn('surpriseRadarError',dash());self.assertTrue(dash()['surpriseRadar']['fixtureStale'])
if __name__=='__main__':unittest.main()
