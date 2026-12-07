"""Optional offline smoke: use real snapshot CSVs, archived model and cached external data.
All writes go into a disposable directory; freshness is simulated, never published.
"""
import sys, json, shutil, tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'app'))
import update,adaptive
from datetime import datetime,timezone

def main():
    raw=ROOT/'raw';source=ROOT/'data';Client=update.external_data.Client
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as s:
        d=Path(tmp)/'data';shutil.copytree(source,d)
        original={p:json.loads((source/p).read_text())['predictions'] for p in ['ledger.json','forecast-ledger.json','context-ledger.json']}
        s.enter_context(patch.object(update,'DATA',d));s.enter_context(patch.object(update,'fetch_cached',side_effect=lambda url,key,log:(update.parse_csv_bytes((raw/(key+'.csv')).read_bytes()),False)))
        fixtures=update.parse_csv_bytes((raw/'fixtures.csv').read_bytes())
        if not update.has_future_fixtures(fixtures):print('Snapshot fixtures expired; only no-new-prediction path tested')
        s.enter_context(patch.object(update,'fetch_fixtures',return_value=(fixtures,False,'offline fixture replay (simulated freshness)',[])))
        s.enter_context(patch.object(update,'backup_fixtures',return_value=([],{})))
        s.enter_context(patch.object(update.external_data,'Client',side_effect=lambda root,budget:Client(root,budget=0)))
        s.enter_context(patch.object(update,'ensure_model',side_effect=lambda histories,path:json.loads(path.read_text())))
        update.main()
        dash=json.loads((d/'dashboard.json').read_text());policy=json.loads((d/'adaptive-model.json').read_text());new=json.loads((d/'selection-ledger.json').read_text())['predictions']
        assert dash['version']=='2.0' and all(c['tier']=='İZLEME' for m in dash['monitoring'] for c in m['candidates'])
        # Old records must retain immutable forecasts/decisions; only audit & settlement fields may change.
        mutable={'status','hg','ag','won','settledAt','outcomes','forwardTestEligible','auditReason','auditedKickoffAt','displayStatus','latest','locked'}
        for p,old in original.items():
            after=json.loads((d/p).read_text())['predictions'];assert len(after)>=len(old),p
            def key(x):return (x['id'],x.get('modelVersion'))
            if p!='context-ledger.json':
                index={key(x):x for x in after}
                for r in old:
                    for k,v in r.items():
                        if k not in mutable:assert index[key(r)].get(k)==v,(p,k)
        print('SMOKE PASS:',len(dash['predictions']),'fixtures;',len(new),'simulated new selections;',policy['status'],policy.get('counts'),'legacy history preserved')
        # Optional test-only dashboard, never part of the update package.
        if len(sys.argv)>1:Path(sys.argv[1]).write_text(json.dumps(dash,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
