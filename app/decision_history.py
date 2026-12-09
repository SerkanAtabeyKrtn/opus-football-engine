"""Append-only observed decision changes; never used for training or performance."""
from lifecycle import kickoff, iso, identity
from engine import parse_date


def record(events, p, when, source, c, origin='live'):
    start=kickoff(p)
    if not start or not when or when>=start or not c or not c.get('market'): return
    key=identity(p['league'],p)
    market=c['market']
    old=next((e for e in reversed(events) if e['key']==key and e['source']==source and e['market']==market),None)
    if old and parse_date(old['at'])>=when: return
    if not old and c['tier'] not in ('ADAY','İZLEME','OPUS'): return
    state=(c['tier'],c.get('p'),c.get('reason'),c.get('marketP'),c.get('referenceOdds'))
    if old and state==(old['tier'],old['p'],old['reason'],old.get('marketP'),old.get('referenceOdds')): return
    event={k:p.get(k) for k in ('id','league','leagueName','date','time','home','away')}
    event.update(key=key,source=source,market=market,tier=state[0],p=state[1],reason=state[2],at=iso(when),kickoffAt=iso(start),origin=origin,marketP=state[3],referenceOdds=state[4],edge=(state[1]-state[3] if state[1] is not None and state[3] is not None else None))
    events.append(event)


def observe(events,p,when,origin='live'):
    for c in p.get('candidates',[]): record(events,p,when,'system',c,origin)
    opus=p.get('opus')
    key=identity(p['league'],p)
    previous={e['market']:e for e in events if e['key']==key and e['source']=='opus'}
    for k,e in previous.items():
        if e['tier']=='OPUS' and (not opus or opus['market']!=k):
            record(events,p,when,'opus',dict(market=k,tier='PAS',p=p.get('opusModel',{}).get(k),reason='Bağımsız OPUS seçimi artık bu pazarda değil.'),origin)
    if opus: record(events,p,when,'opus',opus,origin)


def migrate(events, forecasts, selections, previous):
    """Recover only actual timestamped observations; never infer missing history."""
    if events: return
    items=[]
    for p in forecasts:
        if p.get('modelVersion')=='2.0' and p.get('forwardTestEligible'):
            items.append((parse_date(p.get('createdAt')),0,p,'forecast'))
    for p in selections:
        if p.get('modelVersion')=='2.0' and p.get('forwardTestEligible'):
            items.append((parse_date(p.get('createdAt')),1,p,'selection'))
    if previous.get('version')=='2.0' and not previous.get('freshness',{}).get('fixtureStale'):
        for p in previous.get('predictions',[]):
            # In V2.0, stale per-league analyses had all candidates replaced with a source error.
            if any('Kaynak kontrolü başarısız' in c.get('reason','') for c in p.get('candidates',[])): continue
            items.append((parse_date(p.get('calculatedAt')),2,p,'snapshot'))
    for when,kind,p,origin in sorted((x for x in items if x[0]),key=lambda x:(x[0],x[1])):
        if kind==1: record(events,p,when,p['source'],p,origin)
        else: observe(events,p,when,origin)
