import copy,sys,unittest
from datetime import datetime, timezone,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import adaptive,engine,forecast_audit
from lifecycle import iso
UTC=timezone.utc
BASE=datetime(2026,1,1,tzinfo=UTC)
PROBS={'HOME':.65,'DRAW':.2,'AWAY':.15,'O25':.65,'U25':.35,'BTTS_YES':.55,'BTTS_NO':.45}

def fixture(i, day=None, **kw):
    created=BASE+timedelta(days=i if day is None else day)
    start=created+timedelta(hours=2); settled=start+timedelta(hours=3)
    hg,ag=[(2,1),(1,1),(0,2),(3,0),(1,2)][i%5]
    return dict(id=str(i),league='E0',leagueName='Premier League',home='A'+str(i),away='B',date=start.date().isoformat(),time='02:00',createdAt=iso(created),kickoffAt=iso(start),settledAt=iso(settled),status='SETTLED',forwardTestEligible=True,modelVersion='1.7',model=copy.deepcopy(PROBS),rawModel=copy.deepcopy(PROBS),outcomes={k:engine.outcome(k,hg,ag) for k in engine.MARKETS},**kw)

def prediction():
    r=fixture(1);r.update(modelVersion='2.0',modelId='base',baselineModel=PROBS.copy(),context={},market={},decision={'tier':'PAS'},candidates=[])
    r['candidates']=[dict(market=k,p=v,tier='PAS',score=0,marketP=None,referenceOdds=None,evidence={'eligible':False}) for k,v in PROBS.items()]
    return r

class AdaptiveTests(unittest.TestCase):
    def test_future_and_late_results_excluded_and_deduplicated(self):
        good=fixture(1); duplicate=copy.deepcopy(good);duplicate['id']='other';late=fixture(2);late['createdAt']=late['kickoffAt']; future=fixture(3);future['settledAt']=iso(BASE+timedelta(days=200)); invalid=fixture(4);invalid['outcomes']['HOME']=2
        rows=adaptive.valid_rows([good,duplicate,late,future,invalid],BASE+timedelta(days=20));self.assertEqual(len(rows),1)
    def test_training_and_holdout_cannot_modify_fitted_coefficients(self):
        now=BASE+timedelta(days=400);records=[fixture(i) for i in range(300)];rows=adaptive.valid_rows(records,now); a=adaptive.train(rows,now)
        self.assertEqual(a['status'],'evaluated');self.assertEqual(a['counts'],{'fit':150,'validation':90,'holdout':60})
        changed=copy.deepcopy(rows)
        for r in changed[240:]:r['y']={k:engine.outcome(k,4,0) for k in engine.MARKETS}
        b=adaptive.train(changed,now)
        for f in a['families']:
            self.assertEqual(a['families'][f]['ridge'],b['families'][f]['ridge']);self.assertEqual(a['families'][f]['validation'],b['families'][f]['validation']);self.assertEqual(a['families'][f]['challenger'],b['families'][f]['challenger'])
    def test_embargo_blocks_unsettled_training_rows(self):
        now=BASE+timedelta(days=400);r=[fixture(i) for i in range(300)]
        for x in r[:100]:x['settledAt']=iso(BASE+timedelta(days=200))
        a=adaptive.train(adaptive.valid_rows(r,now),now);self.assertEqual(a['status'],'insufficient');self.assertEqual(a['counts']['fit'],50)
    def test_weekly_and_new_holdout_guard(self):
        now=BASE+timedelta(days=400);r=[fixture(i) for i in range(300)]
        a,_=adaptive.ensure(r,{},now);self.assertEqual(a['status'],'evaluated')
        b,_=adaptive.ensure(r,a,now+timedelta(days=1));self.assertEqual(a,b)
        b,_=adaptive.ensure(r,a,now+timedelta(days=8));self.assertEqual(a['id'],b['id']);self.assertEqual(b['lastAttemptStatus'],'insufficient');c,_=adaptive.ensure(r,b,now+timedelta(days=9));self.assertEqual(c,b)
    def test_thresholds_conservative_and_local(self):
        now=BASE+timedelta(days=100);r=adaptive.valid_rows([fixture(i) for i in range(60)],now)
        for x in r:x['y']['HOME']=0
        e=adaptive.evidence(r,'E0','HOME','baseline',now);self.assertEqual(e['scope'],'league');self.assertGreater(e['threshold'],.55);self.assertLessEqual(e['threshold'],.70)
        self.assertEqual(adaptive.evidence([],'E0','HOME','baseline',now)['threshold'],.55)
    def test_independent_no_odds_and_no_gate(self):
        p=prediction();pr={'model':PROBS.copy(),'rawModel':PROBS.copy(),'strengths':{'nH':12,'nA':12},'decision':{'candidates':p['candidates']}}
        x=adaptive.apply(pr,'E0',{},[],BASE);self.assertEqual(x['decision']['best']['tier'],'PAS');self.assertEqual(x['opus']['tier'],'OPUS');self.assertTrue(any(c['tier']=='İZLEME' for c in x['decision']['candidates']))
        for ks in adaptive.FAMILIES.values():self.assertAlmostEqual(sum(x['model'][k] for k in ks),1);self.assertAlmostEqual(sum(x['opusModel'][k] for k in ks),1)
        self.assertFalse(any(c['tier']=='ADAY' for c in x['decision']['candidates']))
    def test_alternative_model_never_inherits_legacy_approval(self):
        p=prediction();c=p['candidates'][0];c.update(referenceOdds=2,marketP=.5,evidence={'eligible':True})
        pr={'model':PROBS.copy(),'rawModel':PROBS.copy(),'strengths':{'nH':12,'nA':12},'decision':{'candidates':p['candidates']}}
        a={'families':{'result':{'system':'blend'}}};adaptive.apply(pr,'E0',a,[],BASE);self.assertEqual(c['tier'],'İZLEME')
    def test_lock_independent_and_settlement(self):
        p=prediction();p['candidates'][0].update(tier='İZLEME');p['opus']={'market':'O25','tier':'OPUS','p':.75,'referenceOdds':None};r=[]; now=BASE+timedelta(days=1)
        adaptive.register(r,p,now);self.assertEqual(len(r),2);old=copy.deepcopy(r);p['opus']['p']=.99;p['candidates'][0]['p']=.99;adaptive.register(r,p,now+timedelta(minutes=1));self.assertEqual(r,old)
        adaptive.register(r,p,now+timedelta(days=1));self.assertEqual(r,old)
        hist={'E0':[dict(Date=p['date'],HomeTeam=p['home'],AwayTeam=p['away'],FTHG=2,FTAG=1)]};adaptive.settle(r,hist,now+timedelta(days=1));self.assertTrue(all(x['status']=='SETTLED' and x['won'] for x in r));self.assertEqual(r[1]['p'],.75)
    def test_market_comparison_is_metadata_not_selection_gate(self):
        p=prediction();p['candidates'][0].update(marketP=.50,referenceOdds=2)
        pr={'model':PROBS.copy(),'rawModel':PROBS.copy(),'strengths':{'nH':12,'nA':12},'decision':{'candidates':p['candidates']}}
        adaptive.apply(pr,'E0',{},[],BASE)
        self.assertEqual(pr['opus']['market'],'HOME');self.assertAlmostEqual(pr['opus']['edge'],.15)
        self.assertEqual(pr['opus']['marketP'],.50)
        p['opus']=pr['opus'];rows=[];adaptive.register(rows,p,BASE+timedelta(days=1))
        self.assertEqual(len(rows),2);self.assertTrue(all(r['marketP']==.50 for r in rows));self.assertTrue(all(abs(r['edge']-.15)<1e-9 for r in rows))
    def test_pas_is_not_selection_but_is_forecast(self):
        p=prediction();r=[];now=BASE+timedelta(days=1);adaptive.register(r,p,now);self.assertEqual(r,[])
        first=forecast_audit.register(r,p,now);self.assertEqual(first['baselineModel'],PROBS);self.assertEqual(len(r),1)
if __name__=='__main__':unittest.main()
