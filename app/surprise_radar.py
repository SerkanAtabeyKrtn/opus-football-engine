"""Independent HT/FT observations. Counts are descriptive; locks are forward-only."""
from collections import Counter, defaultdict
from datetime import timedelta, timezone
from math import exp, factorial
from engine import normalize_match, parse_date, safe_num
from lifecycle import eligibility, identity, index_histories, iso, kickoff, record_id, SOURCE_TZ

VERSION = 'radar-1.0'
COMBOS = tuple(f'{h}/{f}' for h in '102' for f in '102')
FOCUS = ('1/2', '2/1', '1/0', '2/0')
MIN_LEAGUE = 80
MIN_TEAM = 8
HALF_LIFE = 180

def result(h, a):
    return '1' if h > a else '2' if h < a else '0'

def scored(row):
    """Reject missing, inconsistent or noninteger scores; HT cannot exceed FT."""
    vals = tuple(safe_num(row.get(k)) for k in ('HTHG','HTAG','FTHG','FTAG'))
    if any(v is None or v < 0 or v != int(v) for v in vals):
        return None
    h, a, f, g = map(int, vals)
    if h > f or a > g:
        return None
    for field, score in [('HTR', result(h,a)), ('FTR', result(f,g))]:
        if row.get(field) and {'H':'1','D':'0','A':'2'}.get(row[field]) != score:
            return None
    return (h,a,f,g)

def complete_rows(histories, now):
    """Deduplicated valid final score pairs; conflicting duplicates excluded."""
    today = now.astimezone(SOURCE_TZ).date()
    found, conflicts = {}, set()
    for code, rows in histories.items():
        for r in rows:
            d = parse_date(r.get('Date') or r.get('date'))
            m = normalize_match(r)
            scores = scored(r)
            if not d or not scores or not m['home'] or not m['away']:
                continue
            day = d.date()
            if day > today:
                continue
            start = kickoff(r)
            if day == today and (not start or start + timedelta(minutes=105) > now):
                continue
            key = identity(code,r)
            if key in found and found[key]['scores'] != scores:
                conflicts.add(key)
                continue
            h,a,f,g = scores
            found[key] = dict(key=key, league=code, day=day, home=m['home'], away=m['away'],
                              scores=scores, combo=result(h,a)+'/'+result(f,g))
    return {k:v for k,v in found.items() if k not in conflicts}

def count_rows(rows):
    counts = Counter(r['combo'] for r in rows)
    return {'n':len(rows), 'counts':{k:counts[k] for k in COMBOS}}

def historical(rows, leagues):
    by = defaultdict(list)
    for r in rows:
        by[r['league']].append(r)
    league_stats, team_stats = [], []
    for code, name in leagues.items():
        rs = by[code]
        league_stats.append(dict(league=code, leagueName=name, **count_rows(rs)))
        teams = defaultdict(lambda: {'home':[],'away':[]})
        for r in rs:
            teams[r['home']]['home'].append(r)
            teams[r['away']]['away'].append(r)
        for t, roles in sorted(teams.items()):
            home, away = roles['home'], roles['away']
            team_stats.append(dict(league=code, team=t, **count_rows(home+away),
                                   home=count_rows(home), away=count_rows(away)))
    return dict(n=len(rows), firstDate=min((x['day'].isoformat() for x in rows),default=None),
                lastDate=max((x['day'].isoformat() for x in rows),default=None),
                leagues=league_stats, teams=team_stats)

def weights(rows, day):
    return [0.5**((day-r['day']).days/HALF_LIFE) for r in rows]

def weighted_distribution(rows, w, prior=None, strength=0):
    counts=Counter()
    for r, weight in zip(rows,w):
        counts[r['combo']]+=weight
    # Uniform pseudo-observations ensure a nonzero base for all nine outcomes.
    prior = prior or {k:1/9 for k in COMBOS}
    den = sum(w)+strength
    return {k:(counts[k]+strength*prior[k])/den for k in COMBOS}

def half_goals(r):
    h,a,f,g=r['scores']
    return h,a,f-h,g-a

def means(rows,w,prior=None,strength=0):
    den=sum(w)+strength
    return [(sum(half_goals(r)[i]*x for r,x in zip(rows,w))+
             (strength*prior[i] if prior else 0))/den for i in range(4)]

def poisson(x):
    p=[exp(-x)*x**k/factorial(k) for k in range(13)]
    s=sum(p)
    return [v/s for v in p]

def joint_poisson(rates):
    """First-half and second-half incremental goals; FT = HT + second-half."""
    hs,as_,h2,a2 = [poisson(r) for r in rates]
    out={k:0.0 for k in COMBOS}
    for h,ph in enumerate(hs):
        for a,pa in enumerate(as_):
            ht=result(h,a)
            for x,px in enumerate(h2):
                for y,py in enumerate(a2):
                    out[ht+'/'+result(h+x,a+y)]+=ph*pa*px*py
    s=sum(out.values())
    return {k:p/s for k,p in out.items()}

def estimate(prior, home, away, day):
    # Strictly before analysis day, not before fixture date (which may be later).
    rs=[r for r in prior if r['day']<day]
    hh=[r for r in rs if r['home']==home]
    aa=[r for r in rs if r['away']==away]
    if len(rs)<MIN_LEAGUE or min(len(hh),len(aa))<MIN_TEAM:
        return None
    w, wh, wa=weights(rs,day),weights(hh,day),weights(aa,day)
    if min(sum(wh),sum(wa))<4:
        return None
    base=weighted_distribution(rs,w,strength=9)
    hd=weighted_distribution(hh,wh,base,12)
    ad=weighted_distribution(aa,wa,base,12)
    empir={k:(hd[k]+ad[k])/2 for k in COMBOS}
    avg=means(rs,w)
    hm,am=means(hh,wh,avg,10),means(aa,wa,avg,10)
    # Two estimates from home/away role history, smoothed toward league means.
    rates=[max(.03,min(3.0,(x+y)/2)) for x,y in zip(hm,am)]
    poisson_p=joint_poisson(rates)
    p={k:.6*empir[k]+.4*poisson_p[k] for k in COMBOS}
    raw=count_rows(rs)
    return {'probabilities':p,'base':base,'historical':{k:raw['counts'][k]/raw['n'] for k in COMBOS},
            'empirical':empir,'poisson':poisson_p,'leagueN':len(rs),'homeN':len(hh),'awayN':len(aa),
            'homeEffectiveWeight':sum(wh),'awayEffectiveWeight':sum(wa)}

def pick(est):
    """Exploratory watch only. No forced quota, no profitability claim."""
    if not est:
        return None
    candidates=[]
    for k in FOCUS:
        p, b = est['probabilities'][k],est['base'][k]
        lift=p-b
        # Require relative + absolute uplift AND at least one team estimator
        # above its league reference. These are screening gates, not validated odds.
        if p>=.025 and lift>=.008 and p>=1.15*b and est['empirical'][k]>b:
            candidates.append((lift,k,p,b))
    if not candidates:
        return None
    lift,k,p,b=max(candidates)
    return {'market':k,'p':p,'leagueP':b,'historicalP':est['historical'][k],
            'edge':lift,'empiricalP':est['empirical'][k],'poissonP':est['poisson'][k],
            'leagueN':est['leagueN'],'homeN':est['homeN'],'awayN':est['awayN'],
            'referenceOdds':None, 'marketP':None, 'tier':'SÜRPRİZ İZLEME',
            'reason':'İlk yarı/maç sonu takım ve lig geçmişine göre lig referansından yüksek tahmin. Piyasa oranı yok; deneysel izleme.'}

def run(histories, fixtures, leagues, records, now, fixture_stale=False, stale_leagues=(), clock=None):
    """Settle previously locked observations and scan independent of main model."""
    clock=clock or (lambda:now)
    final=complete_rows(histories,now)
    full_results,_=index_histories(histories)
    rows=list(final.values())
    hist=historical(rows,leagues)
    by=defaultdict(list)
    for r in rows: by[r['league']].append(r)
    locked={identity(r['league'],r):r for r in records}
    # Mark results only when final HT and FT are both available.
    for key,r in locked.items():
        start=kickoff(r)
        actual=final.get(key)
        if r.get('status')=='PENDING' and actual and start and start<=now:
            h,a,f,g=actual['scores']
            r.update(status='SETTLED', actual=actual['combo'], htHome=h,htAway=a,ftHome=f,ftAway=g,
                     won=r['market']==actual['combo'], settledAt=iso(now))
    checks={}
    seen=set()
    coverage={'eligible':0,'evaluated':0,'qualified':0,'insufficient':0,'noSignal':0,'unreliable':0}
    for f in fixtures:
        code=(f.get('Div') or f.get('League') or f.get('league') or '').strip()
        m=normalize_match(f)
        if code not in leagues or not m['home'] or not m['away'] or eligibility(code,f,full_results,now):
            continue
        key=identity(code,f)
        start=kickoff(f)
        if key in seen or start>now+timedelta(days=14):
            continue
        seen.add(key)
        mid=record_id(code,f)
        coverage['eligible']+=1
        if fixture_stale or code in stale_leagues:
            coverage['unreliable']+=1
            checks[mid]={'state':'unreliable'}
            continue
        est=estimate(by[code],m['home'],m['away'],now.astimezone(SOURCE_TZ).date())
        if est is None:
            coverage['insufficient']+=1
            checks[mid]={'state':'insufficient'}
            continue
        coverage['evaluated']+=1
        candidate=pick(est)
        if not candidate:
            coverage['noSignal']+=1
            checks[mid]={'state':'noSignal'}
            continue
        created=clock()
        if start<=created:
            continue
        coverage['qualified']+=1
        checks[mid]={'state':'candidate','market':candidate['market'],'p':candidate['p']}
        if key in locked:
            continue
        rec=dict(candidate,id=mid,league=code,leagueName=leagues[code],home=m['home'],away=m['away'],
                 date=m['date'],time=m['time'],kickoffAt=iso(start),createdAt=iso(created),
                 version=VERSION,source='radar',forwardTestEligible=True,status='PENDING',won=None)
        records.append(rec);locked[key]=rec
    return dict(version=VERSION,updatedAt=iso(now),historical=hist,coverage=coverage,
                fixtureStale=fixture_stale,staleLeagues=sorted(stale_leagues),checks=checks,records=records)
