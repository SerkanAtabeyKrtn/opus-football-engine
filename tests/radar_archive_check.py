"""Offline chronological descriptive diagnostic; never writes the live ledger."""
import sys,csv,argparse,json
from pathlib import Path
from datetime import datetime,timezone,date
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import surprise_radar as radar
from update import LEAGUES
p=argparse.ArgumentParser()
p.add_argument('--as-of',default='2026-12-07T16:00:00+00:00')
p.add_argument('--start',default='2026-11-07')
p.add_argument('--end',default='2026-12-03')
args=p.parse_args()
now=datetime.fromisoformat(args.as_of)
assert now.tzinfo is not None
hist={c:[] for c in LEAGUES}
for file in (ROOT/'raw').glob('????_*.csv'):
    code=file.stem.split('_')[1]
    if code in hist:
        with file.open(encoding='utf-8-sig',errors='replace') as handle:
            hist[code]+=list(csv.DictReader(handle))
rows=list(radar.complete_rows(hist,now).values())
summary=radar.historical(rows,LEAGUES)
by=defaultdict(list)
for x in rows:by[x['league']].append(x)
start,end=date.fromisoformat(args.start),date.fromisoformat(args.end)
n=w=scanned=eligible=0;ps=[];bs=[];groups=defaultdict(lambda:[0,0])
for x in rows:
    if not start<=x['day']<=end:continue
    scanned+=1
    e=radar.estimate(by[x['league']],x['home'],x['away'],x['day'])
    if e:eligible+=1
    c=radar.pick(e)
    if c:
        win=int(c['market']==x['combo'])
        n+=1;w+=win;ps.append(c['p']);bs.append(c['leagueP'])
        groups[c['market']][0]+=1;groups[c['market']][1]+=win
print(json.dumps({'historyMatches':summary['n'],'leagues':summary['leagues'],
                  'retrospective':{'scanned':scanned,'eligible':eligible,'picks':n,'wins':w,
                  'meanP':sum(ps)/n if n else None,'meanLeagueP':sum(bs)/n if n else None,
                  'combos':dict(groups),'liveLedgerWritten':False}},ensure_ascii=False,indent=2))
