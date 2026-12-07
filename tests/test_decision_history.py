import sys,unittest,copy
from pathlib import Path
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import decision_history as h
from lifecycle import iso

class DecisionHistory(unittest.TestCase):
    def test_migration_and_no_invented_history(self):
        t=datetime(2026,12,7,10,tzinfo=timezone.utc)
        p=dict(id='m',league='SP2',leagueName='La Liga 2',date='2026-12-07',time='18:00',home='A',away='B',kickoffAt=iso(t+timedelta(hours=8)),modelVersion='2.0',forwardTestEligible=True,createdAt=iso(t),candidates=[dict(market='O25',tier='İZLEME',p=.64,reason='watch')],opus=dict(market='O25',tier='OPUS',p=.66,reason='independent'))
        later={**p,'calculatedAt':iso(t+timedelta(hours=1)),'candidates':[dict(market='O25',tier='PAS',p=.54,reason='threshold')],'opus':None}
        e=[];h.migrate(e,[p],[],dict(version='2.0',predictions=[later]));self.assertEqual([x['tier'] for x in e],['İZLEME','OPUS','PAS','PAS']);self.assertEqual(e[0]['p'],.64)
        old=copy.deepcopy(e);h.observe(e,later,t+timedelta(hours=2));self.assertEqual(e,old);h.observe(e,p,t+timedelta(hours=9));self.assertEqual(e,old);h.migrate(e,[p],[],{});self.assertEqual(e,old)
        # A stale snapshot must not fabricate a reversal.
        e=[];h.migrate(e,[p],[],dict(version='2.0',freshness={'fixtureStale':True},predictions=[later]));self.assertEqual([x['tier'] for x in e],['İZLEME','OPUS'])
if __name__=='__main__':unittest.main()
