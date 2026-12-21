"""Rebuild online corrections from immutable resolved outcomes. No label imputation."""
import json, math, datetime as dt
from collections import defaultdict
from news36 import evaluate
from model41 import K,score
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')

def bucket(p,event):
    top=max(K,key=p.get)
    return top,int(p[top]>=.60),int(event>0)-int(event<0)

def state(db,now):
    # The date of availability, not merely the calendar date of a price, matters.
    stamp=now.astimezone(dt.timezone.utc).isoformat()
    day=now.astimezone(IST).date().isoformat()
    rows=db.execute("""SELECT f.anchor,f.published_probs,o.actual_direction,
       json_extract(f.news,'$.event36.strength'),json_extract(f.news,'$.online43'),
       o.verified,o.session,f.created
       FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
       WHERE o.actual_direction IN ('up','side','down') AND o.reason IS NULL
       AND o.session>f.anchor AND o.session<=? AND o.verified<=? AND o.verified>f.created
       ORDER BY f.anchor DESC, f.symbol""",(day,stamp))
    days=set();memory=defaultdict(lambda:defaultdict(list)); pairs=defaultdict(list)
    n=0;latest=None
    for anchor,raw,y,x,trial,verified,target,created in rows:
        if len(days)>=60 and anchor not in days:break
        issued=dt.datetime.fromisoformat(created).astimezone(IST)
        resolved=dt.datetime.fromisoformat(verified).astimezone(IST)
        if str(issued.date())!=anchor or issued.hour<16 or resolved<dt.datetime.fromisoformat(target+'T16:00:00').replace(tzinfo=IST):continue
        if resolved>now:continue
        days.add(anchor)
        p=json.loads(raw)
        k=bucket(p,x or 0)
        memory[k][anchor].append([int(c==y)-p[c] for c in K])
        latest=max(latest or verified,verified)
        if trial:
            pred=json.loads(trial)
            pairs[anchor].append((anchor,p,y,pred))
        n+=1
    # Cap the weight of correlated calls from a single market day. Shrink small groups.
    offsets={}
    for k,byday in memory.items():
        residual=[0.]*3;mass=0.
        for date,values in byday.items():
            age=(dt.date.fromisoformat(day)-dt.date.fromisoformat(date)).days
            w=2**(-age/30)*min(1.,len(values)/20)
            mass+=w
            for j in range(3):residual[j]+=w*sum(v[j] for v in values)/len(values)
        offsets[k]=[max(-.18,min(.18,2*r/(mass+6))) for r in residual]
    base,new=score(pairs,1),score(pairs,3)
    wins=sum(evaluate(g,3)['loss']<evaluate(g,1)['loss'] for g in pairs.values())
    count=sum(map(len,pairs.values()))
    def balanced(i):
        hits=defaultdict(list)
        for group in pairs.values():
            for r in group:hits[r[2]].append(max(K,key=r[i].get)==r[2])
        return sum(sum(g)/len(g) for g in hits.values())/3 if len(hits)==3 else None
    better=bool(count>=300 and len(pairs)>=20 and wins*2>len(pairs) and balanced(1) is not None
       and balanced(3)>=balanced(1) and new['accuracy']>=base['accuracy']
       and new['loss']<.98*base['loss'] and new['brier']<base['brier'])
    return offsets,dict(learned=n,dates=len(days),last=latest,paired=count,sessions=len(pairs),wins=wins,
                        original=base,adjusted=new,better=better)

def predict(offsets,p,event):
    if not offsets:return None
    tilt=offsets.get(bucket(p,event),[0.]*3)
    q={k:p[k]*math.exp(tilt[i]) for i,k in enumerate(K)}
    return {k:v/sum(q.values()) for k,v in q.items()}

def paper(db,asof):
    """Equal-weight daily basket of UP signals entered at next open. Illustrative fills."""
    daily=defaultdict(list); missing=0
    for raw,session,entry,close,created in db.execute("""SELECT f.published_probs,o.session,t.entry,o.actual_close,f.created
       FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
       LEFT JOIN fp_open34 t USING(symbol,anchor)
       WHERE o.verified<=? AND o.verified>f.created AND o.actual_direction IS NOT NULL
         AND o.reason IS NULL AND o.session>f.anchor ORDER BY o.session DESC""",
       (asof.astimezone(dt.timezone.utc).isoformat(),)):
        p=json.loads(raw)
        if p['up']<.6 or p['up']-max(p['down'],p['side'])<.15-1e-12:continue
        if dt.datetime.fromisoformat(created).astimezone(IST).date().isoformat()>=session:continue
        if not entry or entry<=0 or not close or close<=0:missing+=1;continue
        daily[session].append(close/entry-1)
    returns=[sum(g)/len(g) for g in daily.values()]
    return dict(trades=sum(map(len,daily.values())),days=len(daily),missing=missing,
                mean=sum(returns)/len(returns) if returns else None)
