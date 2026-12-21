import sys,unittest,copy
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import surprise_radar as r
from lifecycle import iso
NOW=datetime(2026,12,7,12,tzinfo=timezone.utc)
LEAGUES={'E0':'Premier League'}
def row(days,home='A',away='B',scores=(1,0,1,1)):
    d=NOW+timedelta(days=days)
    h,a,f,g=scores
    return dict(Div='E0',Date=d.strftime('%d/%m/%Y'),Time='12:00',HomeTeam=home,AwayTeam=away,HTHG=h,HTAG=a,FTHG=f,FTAG=g)
def fixture():
    x=row(1);return {k:v for k,v in x.items() if k not in ('HTHG','HTAG','FTHG','FTAG')}
def history():
    rows=[row(-i-2,'C'+str(i),'D'+str(i),(0,0,1,0)) for i in range(100)]
    rows += [row(-i-5,'A','Away'+str(i),(1,0,1,1)) for i in range(20)]
    rows += [row(-i-5,'Home'+str(i),'B',(1,0,1,1)) for i in range(20)]
    return {'E0':rows}
class RadarTests(unittest.TestCase):
    def test_score_combos_all_nine(self):
        for h,a in [(1,0),(0,0),(0,1)]:
            for f,g in [(3,2),(3,3),(2,3)]:
                self.assertEqual(r.scored(row(-1,scores=(h,a,f,g))),(h,a,f,g))
        self.assertIsNone(r.scored(row(-1,scores=(2,0,1,0))))
        self.assertIsNone(r.scored({**row(-1),'HTHG':''}))
        self.assertIsNone(r.scored({**row(-1),'HTR':'A'}))
    def test_dedupe_and_future_exclusion(self):
        a=row(-1);b={**a,'FTHG':2}
        self.assertEqual(len(r.complete_rows({'E0':[a,a,row(1),row(0)]},NOW)),1)
        self.assertEqual(len(r.complete_rows({'E0':[a,b]},NOW)),0)
        self.assertEqual(len(r.complete_rows({'E0':[row(0)]},NOW+timedelta(hours=3))),1)
    def test_historical_counts(self):
        h=r.historical(list(r.complete_rows(history(),NOW).values()),LEAGUES)
        self.assertEqual(h['n'],140)
        self.assertEqual(sum(h['leagues'][0]['counts'].values()),140)
        a=next(x for x in h['teams'] if x['team']=='A')
        self.assertEqual(a['home']['counts']['1/0'],20)
        self.assertEqual(a['away']['n'],0)
    def test_no_same_day_or_future_training(self):
        rows=list(r.complete_rows(history(),NOW).values());day=NOW.date()
        a=r.estimate(rows,'A','B',day)
        later=[{**rows[0],'day':day,'combo':'1/2','scores':(1,0,1,4),'home':'A','away':'B'}]
        b=r.estimate(rows+later,'A','B',day)
        self.assertEqual(a,b)
        self.assertAlmostEqual(sum(a['probabilities'].values()),1)
        self.assertAlmostEqual(sum(a['poisson'].values()),1)
        self.assertEqual(r.pick(a)['market'],'1/0')
        self.assertIsNone(r.estimate(rows,'Missing','B',day))
        self.assertIsNone(r.pick(None))
        flat={**a,'probabilities':a['base'],'empirical':a['base']}
        self.assertIsNone(r.pick(flat))
    def test_lock_and_settle_without_rewriting(self):
        h=history();f=fixture();records=[]
        stale=r.run(h,[f],LEAGUES,records,NOW,True);self.assertEqual(records,[])
        fresh=r.run(h,[f,f],LEAGUES,records,NOW);self.assertEqual(len(records),1)
        self.assertEqual(fresh['coverage']['qualified'],1)
        self.assertEqual(records[0]['market'],'1/0')
        self.assertIsNone(records[0]['marketP'])
        first=copy.deepcopy(records[0])
        with patch.object(r,'pick',return_value=None):
            changed=r.run(h,[f],LEAGUES,records,NOW+timedelta(minutes=30))
        self.assertEqual(records[0],first)
        self.assertEqual(changed['checks'][first['id']]['state'],'noSignal')
        # FT only is insufficient for HT/FT; complete data settles at next run.
        h['E0'].append({**f,'FTHG':1,'FTAG':1})
        r.run(h,[],LEAGUES,records,NOW+timedelta(days=1,hours=3))
        self.assertEqual(records[0]['status'],'PENDING')
        h['E0'].append(row(1,scores=(1,0,1,1)))
        r.run(h,[],LEAGUES,records,NOW+timedelta(days=1,hours=4))
        self.assertEqual(records[0]['actual'],'1/0');self.assertTrue(records[0]['won'])
        self.assertEqual(records[0]['p'],first['p'])
        self.assertEqual(len(records),1)
    def test_lose_and_no_past_lock(self):
        h=history();records=[];f=fixture()
        r.run(h,[f],LEAGUES,records,NOW,clock=lambda:NOW+timedelta(days=2))
        self.assertEqual(records,[])
        r.run(h,[f],LEAGUES,records,NOW)
        h['E0'].append(row(1,scores=(1,0,2,0)))
        r.run(h,[f],LEAGUES,records,NOW+timedelta(days=2))
        self.assertFalse(records[0]['won']);self.assertEqual(records[0]['actual'],'1/1')
if __name__=='__main__':unittest.main()
