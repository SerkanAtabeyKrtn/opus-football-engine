"""Lock every prematch probability vector, including matches with a PAS decision."""
from copy import deepcopy

import engine
from lifecycle import identity, index_histories, iso, kickoff


def register(records, prediction, now):
    start = kickoff(prediction)
    if not start or start <= now:
        return None
    version = prediction['modelVersion']
    key = identity(prediction['league'], prediction)
    old = next((r for r in records if identity(r['league'],r)==key and r['modelVersion']==version),None)
    if old:
        return old
    fields = ('id','league','leagueName','date','time','home','away','modelVersion','modelId',
              'model','rawModel','market','context','decision','candidates')
    item = {key:deepcopy(prediction[key]) for key in fields}
    for field in ('enrichment','baselineModel','opusModel','methods','adaptiveId','opus'):
        if field in prediction:item[field]=deepcopy(prediction[field])
    item.update(createdAt=iso(now),kickoffAt=iso(start),status='PENDING',hg=None,ag=None,
                outcomes=None,forwardTestEligible=True)
    records.append(item)
    return item


def settle(records, histories, now):
    results,_ = index_histories(histories)
    for item in records:
        start,created = kickoff(item),engine.parse_date(item.get('createdAt'))
        item['forwardTestEligible'] = bool(start and created and created < start)
        key = identity(item['league'],item)
        if item['status']=='PENDING' and key in results and start and start <= now:
            hg,ag = results[key]
            item.update(status='SETTLED',hg=hg,ag=ag,settledAt=iso(now),
                        outcomes={k:engine.outcome(k,hg,ag) for k in engine.MARKETS})


def summary(records, version):
    rows = [r for r in records if r.get('modelVersion')==version and r.get('forwardTestEligible')]
    settled = [r for r in rows if r['status']=='SETTLED']
    result = {'version':version,'total':len(rows),'settled':len(settled),
              'pending':sum(r['status']=='PENDING' for r in rows),'markets':{}}
    for market in engine.MARKETS:
        data = [(r['model'][market],r['outcomes'][market]) for r in settled]
        result['markets'][market] = {'n':len(data),'brier':sum((p-y)**2 for p,y in data)/len(data) if data else None,
            'predicted':sum(p for p,y in data)/len(data) if data else None,
            'observed':sum(y for p,y in data)/len(data) if data else None}
    # Shadow outcomes are measured separately from approved selections.
    shadow = {}
    for market in engine.MARKETS:
        chosen = [(r['model'][market],r['outcomes'][market]) for r in settled
                  if any(c.get('market')==market and c.get('tier')=='İZLEME'
                         for c in r.get('candidates',[]))]
        shadow[market] = {'n':len(chosen),
            'brier':sum((p-y)**2 for p,y in chosen)/len(chosen) if chosen else None,
            'predicted':sum(p for p,y in chosen)/len(chosen) if chosen else None,
            'observed':sum(y for p,y in chosen)/len(chosen) if chosen else None}
    result['monitoringMarkets']=shadow
    return result


def evidence(records, now):
    """Descriptive evidence only: no promotion or profit inference from retrospective slices."""
    from datetime import timedelta
    from math import sqrt
    groups = {}
    for r in records:
        start = kickoff(r)
        settled = engine.parse_date(r.get('settledAt'))
        created = engine.parse_date(r.get('createdAt'))
        if r.get('modelVersion') != '1.7' or r.get('status') != 'SETTLED' or not r.get('forwardTestEligible') or not (created and start and settled and created < start <= settled <= now):
            continue
        for c in r.get('candidates', []):
            k = c.get('market')
            if c.get('tier') != 'İZLEME' or k not in engine.MARKETS: continue
            for days in (30,60,90):
                if start < now-timedelta(days=days): continue
                for league in ('ALL',r['league']):
                    g = groups.setdefault((league,k,days),[])
                    g.append((r['model'][k],r['outcomes'][k]))
    result = {}
    for (league,k,days), pairs in groups.items():
        n=len(pairs); wins=sum(y for p,y in pairs); rate=wins/n; z=1.96
        lower=(rate+z*z/(2*n)-z*sqrt(rate*(1-rate)/n+z*z/(4*n*n)))/(1+z*z/n)
        result.setdefault(league,{}).setdefault(k,{})[str(days)]={'n':n,'wins':wins,'hitRate':rate,'lower95':max(0,lower),'brier':sum((p-y)**2 for p,y in pairs)/n,'meanProbability':sum(p for p,y in pairs)/n}
    return result
