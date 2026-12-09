"""V2 forward-only policy. Legacy model/ledgers are not rewritten by training."""
from collections import defaultdict
from datetime import timedelta
from copy import deepcopy
import hashlib, json, math
import numpy as np
import calibration
import engine
from lifecycle import kickoff, identity, iso, index_histories
from quality_model import FAMILIES

VERSION = '2.0'
SPEC = 'forward-policy-2.0.1'
METHODS = ('baseline', 'poisson', 'blend', 'ridge')
MIN_FIT, MIN_EVAL = 100, 50


def valid_rows(records, now):
    """One original, verifiable forecast per match; never use a result known later."""
    out = {}
    for r in records:
        start, created, settled = kickoff(r), engine.parse_date(r.get('createdAt')), engine.parse_date(r.get('settledAt'))
        if not (r.get('modelVersion') in ('1.7', VERSION) and r.get('status') == 'SETTLED' and r.get('forwardTestEligible') and start and created and settled and created < start <= settled < now):
            continue
        baseline = r.get('baselineModel') if r.get('modelVersion') == VERSION else r.get('model')
        raw = r.get('rawModel', {})
        y = r.get('outcomes') or {}
        if not baseline or not all(isinstance(v.get(k), (int,float)) and math.isfinite(v[k]) and 0 <= v[k] <= 1 for v in (baseline,raw) for k in engine.MARKETS):
            continue
        if not all(y.get(k) in (0,1) for k in engine.MARKETS): continue
        if not all(sum(y[k] for k in ks)==1 and all(abs(sum(v[k] for k in ks)-1)<1e-5 for v in (baseline,raw)) for ks in FAMILIES.values()): continue
        key = identity(r['league'],r)
        row = dict(start=start, created=created, settled=settled, league=r['league'], raw=raw, baseline=baseline, y=y)
        if key not in out or created < out[key]['created']: out[key]=row
    return sorted(out.values(),key=lambda r:r['created'])


def features(row, ks):
    return [math.log(max(row['raw'][k],.001)/max(row['raw'][ks[-1]],.001)) for k in ks[:-1]]


def distribution(method, row, ks, ridge=None):
    b=[row['baseline'][k] for k in ks]; p=[row['raw'][k] for k in ks]
    if method=='poisson': return p
    if method=='blend': return [(a+c)/2 for a,c in zip(b,p)]
    if method=='ridge' and ridge: return calibration.predict(ridge,[features(row,ks)])[0]
    return b


def metric(method, rows, ks, ridge):
    return calibration.metrics([distribution(method,r,ks,ridge) for r in rows], [next(i for i,k in enumerate(ks) if r['y'][k]) for r in rows])


def train(rows, now, previous=None):
    # Cutoffs by prediction creation, with an embargo for unsettled earlier games.
    a = {'spec':SPEC,'trainedAt':iso(now),'families':{},'status':'insufficient','n':len(rows), 'descriptive':{f:{m:metric(m,rows,ks,None) for m in METHODS[:3]} for f,ks in FAMILIES.items()} }
    if len(rows) < MIN_FIT+2*MIN_EVAL: return a
    c1,c2=rows[int(len(rows)*.50)]['created'],rows[int(len(rows)*.80)]['created']
    if previous and previous.get('status')=='evaluated':
        c2=engine.parse_date(previous['trainedAt'])
        older=[r for r in rows if r['created']<c2]
        if not older:return a
        c1=older[int(len(older)*.65)]['created']
    fit=[r for r in rows if r['settled']<c1]
    validation=[r for r in rows if c1<=r['created']<c2 and r['settled']<c2]
    holdout=[r for r in rows if r['created']>=c2]
    a.update(counts={'fit':len(fit),'validation':len(validation),'holdout':len(holdout)},cutoffs=[iso(c1),iso(c2)])
    if len(fit)<MIN_FIT or min(len(validation),len(holdout))<MIN_EVAL:return a
    for family,ks in FAMILIES.items():
        ridge=None
        try: ridge=calibration.fit([features(r,ks) for r in fit],[next(i for i,k in enumerate(ks) if r['y'][k]) for r in fit],len(ks),30)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError): pass
        methods=[m for m in METHODS if m!='ridge' or ridge]
        val={m:metric(m,validation,ks,ridge) for m in methods}
        test={m:metric(m,holdout,ks,ridge) for m in methods}
        # Choose on validation only; holdout is a veto, never a ranking input.
        challenger=min(methods,key=lambda m:val[m]['logLoss'])
        base=test['baseline']; cand=test[challenger]
        system=challenger if cand['logLoss']<=base['logLoss'] and cand['brier']<=base['brier'] else 'baseline'
        # Independent accuracy-oriented policy uses raw-only models, no market/value gate.
        independent=[m for m in ('poisson','ridge') if m in methods]
        opus=max(independent,key=lambda m:(val[m]['accuracy'],-val[m]['logLoss']))
        if test[opus]['accuracy']<test['poisson']['accuracy'] or test[opus]['logLoss']>test['poisson']['logLoss']+.02: opus='poisson'
        a['families'][family]={'system':system,'opus':opus,'ridge':ridge,'validation':val,'holdout':test,'challenger':challenger}
    a['status']='evaluated'
    return a


def ensure(records, previous, now):
    rows=valid_rows(records,now)
    if previous and (not engine.parse_date(previous.get('trainedAt')) or engine.parse_date(previous['trainedAt'])>=now): previous={}
    age=engine.parse_date(previous.get('lastAttemptAt') or previous.get('trainedAt')) if previous else None
    if previous and previous.get('spec')==SPEC and age and timedelta(0)<=now-age<timedelta(days=7):return previous,rows
    try:
        artifact=train(rows,now,previous)
        # A failed or insufficient refresh must not displace a validated artifact.
        if artifact['status']!='evaluated' and previous.get('status')=='evaluated' and previous.get('spec')==SPEC:
            return {**previous,'lastAttemptAt':iso(now),'lastAttemptStatus':'insufficient','lastAttemptCounts':artifact.get('counts',{})},rows
        artifact['id']=hashlib.sha256(json.dumps(artifact,sort_keys=True).encode()).hexdigest()[:16]
        return artifact,rows
    except (ValueError,ArithmeticError,np.linalg.LinAlgError) as exc:
        if previous.get('spec')==SPEC and previous.get('status')=='evaluated':return {**previous,'lastAttemptAt':iso(now),'lastAttemptStatus':'error','lastAttemptError':str(exc)},rows
        return {'spec':SPEC,'status':'fallback','trainedAt':iso(now),'families':{},'error':str(exc),'id':'fallback'},rows


def evidence(rows, league, market, field, now):
    # Recent high-confidence observations; fallback to broader market population.
    recent=[r for r in rows if r['start']>=now-timedelta(days=90) and r[field][market]>=.55]
    local=[r for r in recent if r['league']==league]
    chosen=local if len(local)>=30 else recent
    n=len(chosen)
    gap=sum(r[field][market]-r['y'][market] for r in chosen)/(n+30) if n>=30 else 0
    # Never lower the old safety floor on a small or unverified sample.
    return {'threshold':round(max(.55,min(.70,.55+gap)),3),'n':n,'scope':'league' if len(local)>=30 else 'market','gap':round(gap,4)}


def apply(pr, league, artifact, rows, now):
    baseline={k:pr['model'][k] for k in engine.MARKETS}
    row={'baseline':baseline,'raw':pr['rawModel']}
    pr['baselineModel']=baseline; pr['adaptiveId']=artifact.get('id')
    opus_probs={}; methods={}
    for family,ks in FAMILIES.items():
        f=artifact.get('families',{}).get(family,{})
        system=f.get('system','baseline'); opus=f.get('opus','poisson')
        pr['model'].update(zip(ks,distribution(system,row,ks,f.get('ridge'))))
        opus_probs.update(zip(ks,distribution(opus,row,ks,f.get('ridge'))))
        methods[family]={'system':system,'opus':opus}
    pr['methods']=methods; pr['opusModel']=opus_probs
    sufficient=min(pr['strengths']['nH'],pr['strengths']['nA'])>=8
    eligible=[]
    for c in pr['decision']['candidates']:
        k=c['market']; p=pr['model'][k]; odds=c.get('referenceOdds'); mp=c.get('marketP')
        ev=p*odds-1 if odds and odds>1 else None
        e=evidence(rows,league,k,'baseline',now); threshold=e['threshold']
        # Approval gate was tested on baseline only; new alternative models are observation-only.
        family=next(f for f,ks in FAMILIES.items() if k in ks)
        approved=(sufficient and p>=threshold and ev is not None and ev>=.05 and mp is not None and c.get('evidence',{}).get('eligible') and methods[family]['system']=='baseline')
        watch=sufficient and p>=threshold and (ev is None or ev>=.05) and not approved
        tier='ADAY' if approved else 'İZLEME' if watch else 'PAS'
        reason=f'Dinamik eşik %{threshold*100:.1f}; {e["n"]} geçmiş gözlem. '+('Onay kapısı açık.' if approved else 'Yalnız gözlem.' if watch else 'Olasılık, örneklem veya değer koşulu sağlanmadı.')
        c.update(p=p,edge=p-mp if mp is not None else None,expectedValue=ev,minimumOdds=1.05/max(p,.001),tier=tier,score=ev if approved else 0,isApproved=bool(approved),isMonitoring=bool(watch),reason=reason,adaptive=e)
        oe=evidence(rows,league,k,'raw',now); op=opus_probs[k]
        if sufficient and op>=max(.60,oe['threshold']):
            eligible.append({'market':k,'p':op,'tier':'OPUS','referenceOdds':odds,'marketP':mp,'edge':op-mp if mp is not None else None,'threshold':max(.60,oe['threshold']),'reason':f'Bağımsız {methods[family]["opus"]} modeli; {oe["n"]} geçmiş gözlem.'})
    cs=pr['decision']['candidates']; active=[c for c in cs if c['tier']=='ADAY']
    pr['decision']['best']=max(active,key=lambda c:c['score']) if active else {'market':None,'tier':'PAS','p':None,'marketP':None,'edge':None,'score':0,'reason':'Onaylı aday yok; izleme ayrı değerlendirilir.'}
    pr['opus']=max(eligible,key=lambda c:c['p']) if eligible else None
    return pr


def register(records, prediction, now):
    start=kickoff(prediction)
    if not start or start<=now:return
    candidates=prediction.get('candidates',[])
    active=[c for c in candidates if c['tier']=='ADAY']; watch=[c for c in candidates if c['tier']=='İZLEME']
    system=max(active,key=lambda c:c['score']) if active else max(watch,key=lambda c:c['p']) if watch else None
    key=identity(prediction['league'],prediction)
    for source,c in [('system',system),('opus',prediction.get('opus'))]:
        if not c or any(r['source']==source and identity(r['league'],r)==key for r in records):continue
        item={k:prediction[k] for k in ('id','league','leagueName','date','time','home','away')}
        item.update(source=source,modelVersion=VERSION,modelId=prediction.get('modelId'),adaptiveId=prediction.get('adaptiveId'),createdAt=iso(now),kickoffAt=iso(start),status='PENDING',forwardTestEligible=True,won=None,hg=None,ag=None)
        item.update({k:deepcopy(c.get(k)) for k in ('market','tier','p','referenceOdds','marketP','edge','reason')})
        records.append(item)


def settle(records,histories,now):
    results,_=index_histories(histories)
    for r in records:
        start,created=kickoff(r),engine.parse_date(r.get('createdAt'))
        r['forwardTestEligible']=bool(start and created and created<start)
        key=identity(r['league'],r)
        if r['status']=='PENDING' and start and start<=now and key in results:
            hg,ag=results[key];r.update(status='SETTLED',hg=hg,ag=ag,won=bool(engine.outcome(r['market'],hg,ag)),settledAt=iso(now))
