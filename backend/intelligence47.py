"""Historical pooled challenger and prospective controls. No retroactive forecasts.
Historical data is revised provider history, not an archived point-in-time feed.
All historical labels require adjacent benchmark sessions and no flagged actions.
"""
import datetime as dt
import gzip,json,math,hashlib
from collections import defaultdict,Counter
from statistics import mean
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from autopilot46 import gate,choose,measure
from intraday45 import K,valid
from news36 import adjust
IST=ZoneInfo('Asia/Kolkata')
VERSION='pooled47-v1'

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS fp_history47(
        symbol TEXT PRIMARY KEY,anchor TEXT NOT NULL,created TEXT NOT NULL,samples BLOB NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS fp_review47(
        anchor TEXT PRIMARY KEY,payload TEXT NOT NULL)""")

def features(d,calendar):
    # Close and traded volume are shared across upstream feeds. Do not mix adjusted/raw price series.
    p=pd.to_numeric(d.Close,errors='coerce')
    v=pd.to_numeric(d.get('Volume',pd.Series(np.nan,index=d.index)),errors='coerce')
    dates={date:i for i,date in enumerate(calendar)}
    seq=d.session.map(dates)
    r=p.pct_change(fill_method=None)
    contiguous=seq.diff().eq(1)
    bad=(~contiguous)|~np.isfinite(r)|r.abs().gt(.25)|~np.isfinite(p)|p.le(0)|~np.isfinite(v)|v.le(0)
    for key in ('Dividends','Stock Splits','Capital Gains'):
        if key in d:bad|=pd.to_numeric(d[key],errors='coerce').fillna(1).ne(0)
    if 'Prev' in d:bad|=(pd.to_numeric(d.Prev,errors='coerce')-p.shift()).abs().gt(.011)
    vol=r.rolling(20).std()
    turnover=(p*v).rolling(20).median()
    ratio=v/v.rolling(20).median()
    x=pd.DataFrame(dict(r1=r,r3=p.pct_change(3,fill_method=None),r5=p.pct_change(5,fill_method=None),
        r20=p.pct_change(20,fill_method=None),r60=p.pct_change(60,fill_method=None),
        ma20=p/p.rolling(20).mean()-1,ma60=p/p.rolling(60).mean()-1,
        vol5=r.rolling(5).std(),vol20=vol,vol60=r.rolling(60).std(),
        relativeVolume=np.log(ratio.clip(.01,100)),turnover=np.log(turnover.where(turnover>0)),
        drawdown=p/p.rolling(60).max()-1))
    good=bad.rolling(60).sum().eq(0)&np.isfinite(x).all(axis=1)
    # Research-only liquidity/volatility screen, not a trading recommendation.
    liquid=turnover.ge(10_000_000)&p.ge(10)&vol.le(.08)
    good &= liquid
    samples=[]
    for i in range(max(60,len(d)-181),len(d)-1):
        if good.iloc[i] and not bad.iloc[i+1]:
            change=float(r.iloc[i+1])
            label='up' if change>.0050000001 else 'down' if change<-.0050000001 else 'side'
            samples.append([str(d.session.iloc[i]),str(d.session.iloc[i+1]),x.iloc[i].tolist(),label])
    latest=x.iloc[-1].tolist() if len(d) and good.iloc[-1] else None
    risk=[]
    if len(d):
        if not np.isfinite(turnover.iloc[-1]) or turnover.iloc[-1]<10_000_000:risk.append('Low or missing traded value')
        if p.iloc[-1]<10:risk.append('Low nominal price')
        if not np.isfinite(vol.iloc[-1]) or vol.iloc[-1]>.08:risk.append('High or missing volatility')
        if not good.iloc[-1] and not risk:risk.append('History gap, corporate action or invalid bars')
    return samples,latest,risk

def save(c,symbol,anchor,created,samples):
    if samples:
        blob=gzip.compress(json.dumps(samples,allow_nan=False,separators=(',',':')).encode())
        c.execute("""INSERT INTO fp_history47 VALUES(?,?,?,?) ON CONFLICT(symbol)
            DO UPDATE SET anchor=excluded.anchor,created=excluded.created,samples=excluded.samples
            WHERE excluded.anchor>=fp_history47.anchor""",(symbol,anchor,created,blob))

def load(c,day,at):
    init(c)
    data=[]
    # Alphabetical bias avoided by deterministic hash. Fixed rotation and hard CPU limit.
    rows=list(c.execute('SELECT symbol,samples FROM fp_history47 WHERE anchor<=? AND created<=? AND anchor>=date(?,\'-30 days\')',(day,at,day)))
    rows.sort(key=lambda r:hashlib.sha256(r[0].encode()).digest())
    for symbol,blob in rows[:250]:
        for a,b,x,y in json.loads(gzip.decompress(blob)):
            if a<b<=day and y in K and len(x)==13 and all(math.isfinite(v) for v in x):
                data.append((a,b,x,y))
    return data,len(rows[:250])

def model(name):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.ensemble import HistGradientBoostingClassifier,ExtraTreesClassifier
    if name=='Logistic':return make_pipeline(StandardScaler(),LogisticRegression(C=.12,max_iter=180))
    if name=='Histogram boosting':return HistGradientBoostingClassifier(max_iter=55,max_leaf_nodes=12,min_samples_leaf=70,
        l2_regularization=6,learning_rate=.07,random_state=47,early_stopping=False)
    return ExtraTreesClassifier(n_estimators=40,max_depth=7,min_samples_leaf=40,max_features=.8,n_jobs=1,random_state=47)

def fit(name,rows):
    x=np.array([r[2] for r in rows]);y=[r[3] for r in rows]
    counts=Counter(r[0] for r in rows)
    w=np.array([len(rows)/len(counts)/counts[r[0]] for r in rows])
    if min(y.count(k) for k in K)<30:raise ValueError('Insufficient class diversity')
    m=model(name)
    if name=='Logistic':m.fit(x,y,logisticregression__sample_weight=w)
    else:m.fit(x,y,sample_weight=w)
    return m

def prior(rows):
    g=defaultdict(Counter)
    for a,b,x,y in rows:g[a][y]+=1
    return {k:mean((v[k]+1)/(sum(v.values())+3) for v in g.values()) for k in K}

def evaluate(m,train,test):
    p=prior(train)
    groups=defaultdict(list)
    probs=m.predict_proba(np.array([r[2] for r in test]))
    for row,q in zip(test,probs):
        groups[row[0]].append((row[3],p,dict(zip(m.classes_,map(float,q)))))
    return dict(baseline=measure(groups,1),candidate=measure(groups,2),days=len(groups),rows=len(test))

def better(r):
    a,b=r['baseline'],r['candidate']
    return b['loss']<a['loss'] and b['brier']<a['brier'] and b['balanced'] is not None and a['balanced'] is not None and b['balanced']>=a['balanced']

def train(rows):
    days=sorted({r[0] for r in rows})
    out=dict(rows=len(rows),days=len(days),models=[],selected=None,ready=False,reason='Waiting for at least 80 historical sessions and 2,000 rows')
    if len(days)<80 or len(rows)<2000:return None,out
    # Selection and independent confirmation, grouped by session, with one-session label purge.
    split,confirm=days[-30],days[-15]
    train=[r for r in rows if r[1]<split]
    validation=[r for r in rows if split<=r[0]<confirm and r[1]<confirm]
    test=[r for r in rows if r[0]>=confirm]
    later=[r for r in rows if r[1]<confirm]
    if min(map(len,(train,validation,test)))<300:return None,out
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=1):
        for name in ('Logistic','Histogram boosting','Extra trees'):
            results=evaluate(fit(name,train),train,validation)
            out['models'].append(dict(name=name,**results))
        candidates=[r for r in out['models'] if better(r)]
        if not candidates:
            out['reason']='No candidate beat historical class-frequency baseline on selection period'
            return None,out
        name=min(candidates,key=lambda r:r['candidate']['loss'])['name']
        out['selected']=name
        proof=evaluate(fit(name,later),later,test)
        out['holdout']=proof
        out['windows']=dict(selection=[split,days[-16]],confirmation=[confirm,days[-1]])
        if not better(proof):
            out['reason']='Selected model failed untouched historical confirmation'
            return None,out
        out.update(ready=True,reason='Historical confirmation passed; awaiting forward proof')
        return fit(name,rows),out

def paired(c,at):
    price=[];news=[]
    for day,created,checked,end,y,raw in c.execute("""SELECT f.anchor,f.created,o.verified,o.session,o.actual_direction,json_extract(f.news,'$.int47')
        FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
        WHERE o.reason IS NULL AND o.session>f.anchor AND o.verified<=? AND f.created<o.verified
        AND json_type(f.news,'$.int47')='object' ORDER BY f.anchor DESC LIMIT 150000""",(at,)):
        if y not in K or not raw:continue
        try:
            issued=dt.datetime.fromisoformat(created).astimezone(IST)
            verified=dt.datetime.fromisoformat(checked).astimezone(IST)
            if str(issued.date())!=day or issued.hour<16 or verified<dt.datetime.fromisoformat(end+'T16:00:00').replace(tzinfo=IST):continue
            r=json.loads(raw)
            if r.get('version')!=VERSION:continue
            if valid(r.get('base')) and valid(r.get('trial')):price.append((day,y,r['base'],r['trial']))
            if valid(r.get('newsBase')) and valid(r.get('newsTrial')):news.append((day,y,r['newsBase'],r['newsTrial']))
        except (TypeError,ValueError,KeyError):continue
    return dict(price=gate(price),news=gate(news))

def freeze(base,model,x,risk,event,gates,allow):
    r=dict(version=VERSION,base=base,risk=risk,trial=None,newsTrial=None)
    chosen=base
    if model is not None and x is not None:
        from threadpoolctl import threadpool_limits
        with threadpool_limits(limits=1):
            q=dict(zip(model.classes_,map(float,model.predict_proba([x])[0])))
        if valid(q):
            r['trial']=q
            if allow:chosen=choose(base,q,gates.get('price',{}))
    # News is a separate prospective experiment on the same chosen price control.
    # Conservative fixed offset; source event strength already handles ambiguity and freshness.
    strength=event.get('strength',0) or 0
    if not risk and event.get('reason')=='eligible' and abs(strength)<=1 and strength:
        r['newsBase']=dict(chosen)
        r['newsTrial']=adjust(chosen,.10*strength)
        if allow:chosen=choose(chosen,r['newsTrial'],gates.get('news',{}))
    r['promoted']=chosen is not base
    return r,chosen

def snapshot(c,at,anchor):
    init(c)
    last=c.execute('SELECT anchor,payload FROM fp_review47 WHERE anchor<=? ORDER BY anchor DESC LIMIT 1',(anchor or '',)).fetchone()
    states=[]
    for s,raw in c.execute("SELECT symbol,json_extract(news,'$.int47') FROM adaptive_forecasts WHERE anchor=? AND json_type(news,'$.int47')='object'",(anchor,)):
        r=json.loads(raw)
        states.append(dict(symbol=s,risk=r.get('risk',[]),trial=r.get('trial'),newsTrial=r.get('newsTrial'),promoted=r.get('promoted',False)))
    return dict(historical=json.loads(last[1]) if last else {},trainedAnchor=last[0] if last else None,
        gates=paired(c,at),stocks=states,cached=c.execute('SELECT count(*) FROM fp_history47').fetchone()[0])
