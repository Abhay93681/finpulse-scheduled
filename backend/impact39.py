"""Prospective news experiment. No fitted probabilities from future returns."""
import datetime as dt
import math
from intelligence32 import news_time
from news33 import tags,key
from news36 import evidence,adjust,event

def make_trial(p,items,at):
    ev=evidence(items,at)
    x=ev['strength']
    trial=adjust(p,0.08*x) if x else dict(p)
    return dict(before=dict(p),after=trial,**ev)

def compare(records,now):
    # First eligible observation per ticker/day prevents overlapping calls dominating the score.
    unique={}
    for r in records:
        pair=r.get('impact39')
        if not pair or not pair['strength'] or r.get('actual') not in ('up','down','side'):continue
        created,verified=news_time(r.get('created')),news_time(r.get('verified'))
        if not created or not verified or not created<verified<=now or r['day']>=str(now.date()):continue
        k=(r['symbol'],r['day'])
        if k not in unique or r['asof']<unique[k]['asof']:unique[k]=r
    dates=sorted({d for _,d in unique},reverse=True)[:60]
    pairs=[r for (_,day),r in unique.items() if day in dates]
    n=len(pairs)
    def score(field):
        if not n:return {}
        loss=brier=hits=0
        for r in pairs:
            p=r['impact39'][field]; y=r['actual']
            loss-=math.log(max(p[y],1e-10))
            brier+=sum((p[k]-int(y==k))**2 for k in p)
            hits+=int(p[y]>max(p[k] for k in p if k!=y))
        return dict(loss=loss/n,brier=brier/n,accuracy=hits/n)
    base,test=score('before'),score('after')
    eligible=(n>=200 and len(dates)>=20 and len({r['actual'] for r in pairs})==3
              and min(sum(r['impact39']['strength']*sign>0 for r in pairs) for sign in (1,-1))>=30
              and test['loss']<.98*base['loss'] and test['brier']<base['brier'] and test['accuracy']>=base['accuracy'])
    return dict(count=n,days=len(dates),base=base,test=test,active=eligible)

def apply(row,lookup,now,report):
    f=row['forecast']
    if not f:return
    cutoff=news_time(f['asof'])
    checked=news_time(row.get('checked'))
    fresh=row.get('feed') and checked and dt.timedelta(0)<=now-checked<=dt.timedelta(minutes=30)
    items=[]
    if fresh:
        for n in row['news']:
            pub=news_time(n.get('at'))
            if not pub or pub>checked or pub>cutoff or not n.get('url','').startswith('https://'):continue
            if tags(lookup,n['title'])!=[row['symbol']]:continue
            items.append(dict(title=n['title'],published=n['at'],label=n['tone']))
    result=make_trial(f['probs'],items,cutoff)
    if not fresh:result['reason']='Feed stale or unavailable'
    result['applied']=bool(report['active'] and result['strength'])
    f['impact39']=result
    if result['applied']:
        f['probs']=dict(result['after'])
        f['model']+=' + news'
        p=f['probs']
        first,second=sorted(p,key=p.get,reverse=True)[:2]
        f['call']=first if p[first]>p[second] else 'tie'
        f['signal']=first if first!='side' and p[first]>=.60 and p[first]-p[second]>=.15 else 'none'
