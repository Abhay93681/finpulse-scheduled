"""Forward-only intraday comparisons using one forecast per stock/session."""
import datetime as dt
import math
from collections import Counter
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')
K=('down','side','up')

def first(records, now):
    seen={}
    for r in records:
        try:
            stamp=dt.datetime.fromisoformat(r['created']).astimezone(IST)
            asof=dt.datetime.fromisoformat(r['asof']).astimezone(IST)
            if str(stamp.date())!=r['day'] or not asof<=stamp<=now or stamp.hour*60+stamp.minute>=930:continue
            key=(r['day'],r['symbol'])
            if key not in seen or stamp<seen[key][0]:seen[key]=(stamp,r)
        except (ValueError,TypeError,KeyError):continue
    return [r for _,r in seen.values()]

def resolved(r,now):
    try:
        checked=dt.datetime.fromisoformat(r['verified']).astimezone(IST)
        close=dt.datetime.fromisoformat(r['day']+'T15:30:00').replace(tzinfo=IST)
        return close<=checked<=now and r.get('actual') in K
    except (KeyError,TypeError,ValueError):return False

def valid(p):
    return isinstance(p,dict) and set(p)==set(K) and all(isinstance(x,(float,int)) and 0<=x<=1 for x in p.values()) and abs(sum(p.values())-1)<1e-5

def score(rows,key):
    def pred(r):
        p=r[key];w=[k for k in K if p[k]==max(p.values())]
        return w[0] if len(w)==1 else 'tie'
    groups={k:[r for r in rows if r['actual']==k] for k in K}
    recalls={k:sum(pred(r)==k for r in g)/len(g) if g else None for k,g in groups.items()}
    return dict(n=len(rows),accuracy=sum(pred(r)==r['actual'] for r in rows)/len(rows) if rows else None,
        balanced=sum(recalls.values())/3 if all(groups.values()) else None,
        brier=sum(sum((r[key][k]-(r['actual']==k))**2 for k in K) for r in rows)/(3*len(rows)) if rows else None,
        direction={k:dict(actual=len(groups[k]),calls=sum(pred(r)==k for r in rows),
            correct=sum(pred(r)==k and r['actual']==k for r in rows),recall=recalls[k]) for k in K})

def report(records,now):
    unique=first(records,now)
    rows=[r for r in unique if resolved(r,now) and valid(r.get('probs'))]
    pairs=[dict(r,comparison46=r.get('control46',r['probs'])) for r in rows if valid(r.get('trial45'))]
    bands=[]
    for threshold in (.60,.70,.80,.90,.99):
        selected=[r for r in rows if max(r['probs']['up'],r['probs']['down'])>=threshold and max(r['probs'],key=r['probs'].get) in ('up','down')]
        bands.append(dict(threshold=threshold,n=len(selected),correct=sum(max(r['probs'],key=r['probs'].get)==r['actual'] for r in selected)))
    return dict(recorded=len(unique),days=len({r['day'] for r in rows}),published=score(rows,'probs'),bands=bands,
        pairedDays=len({r['day'] for r in pairs}),pairedBase=score(pairs,'comparison46'),pairedTrial=score(pairs,'trial45'))

def add_trials(records,rows,now):
    train=[r for r in first(records,now) if r['day']<str(now.astimezone(IST).date()) and resolved(r,now) and
        isinstance(r.get('features'),list) and len(r['features'])==16 and all(isinstance(x,(int,float)) and math.isfinite(x) for x in r['features'])]
    days=sorted({r['day'] for r in train})[-60:]
    train=[r for r in train if r['day'] in days]
    if len(days)<5 or len(train)<150 or any(sum(r['actual']==k for r in train)<20 for k in K):return
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from threadpoolctl import threadpool_limits
    x=[r['features'] for r in train];y=[r['actual'] for r in train]
    n=Counter(r['day'] for r in train);w=[len(train)/len(days)/n[r['day']] for r in train]
    linear=make_pipeline(StandardScaler(),LogisticRegression(C=.08,max_iter=300))
    tree=HistGradientBoostingClassifier(max_iter=40,max_leaf_nodes=7,min_samples_leaf=30,l2_regularization=5,learning_rate=.06,random_state=45,early_stopping=False)
    with threadpool_limits(limits=1):
        linear.fit(x,y,logisticregression__sample_weight=w);tree.fit(x,y,sample_weight=w)
        for row in rows:
            f=row.get('forecast')
            if not f or f.get('trial45') or not valid(f.get('probs')):continue
            if len(f.get('features',[]))!=16 or not all(math.isfinite(x) for x in f['features']):continue
            a=dict(zip(linear.classes_,linear.predict_proba([f['features']])[0]))
            b=dict(zip(tree.classes_,tree.predict_proba([f['features']])[0]))
            f['trial45']={k:float((a[k]+b[k]+f['probs'][k])/3) for k in K}
