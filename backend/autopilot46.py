"""Re-evaluate a frozen challenger without rewriting issued forecasts.
A failed gate uses the unmodified incumbent for new predictions, not a historical edit.
"""
from collections import Counter, defaultdict
from statistics import mean
import math
from intraday45 import valid, first, resolved, K

MIN_PAIRS=300
MIN_DAYS=20
MIN_CLASS=20

def decision(p):
    top=sorted(K,key=p.get,reverse=True)
    return top[0] if p[top[0]]>p[top[1]] else 'tie'

def measure(groups,index):
    rows=[r for g in groups.values() for r in g]
    def loss(g):
        return mean(-math.log(max(r[index][r[0]],1e-12)) for r in g)
    recalls=[mean(decision(r[index])==k for r in rows if r[0]==k) for k in K if any(r[0]==k for r in rows)]
    calls=[r for r in rows if decision(r[index])=='up']
    return dict(loss=mean(loss(g) for g in groups.values()),
        brier=mean(mean(sum((r[index][k]-(r[0]==k))**2 for k in K)/3 for r in g) for g in groups.values()),
        accuracy=mean(decision(r[index])==r[0] for r in rows),balanced=mean(recalls) if len(recalls)==3 else None,
        up=len(calls),precision=mean(r[0]=='up' for r in calls) if calls else None)

def gate(pairs):
    groups=defaultdict(list)
    for day,y,p,q in pairs:
        if y in K and valid(p) and valid(q):groups[day].append((y,p,q))
    groups={d:groups[d] for d in sorted(groups)[-60:]}
    n=sum(map(len,groups.values()))
    classes=Counter(r[0] for g in groups.values() for r in g)
    result=dict(eligible=False,n=n,days=len(groups),minPairs=MIN_PAIRS,minDays=MIN_DAYS,
                classes=dict(classes),reason='Collecting verified paired forecasts',base=None,trial=None,wins=0)
    if not n:return result
    a,b=measure(groups,1),measure(groups,2)
    wins=sum(measure({d:g},2)['loss']<measure({d:g},1)['loss'] for d,g in groups.items())
    result.update(base=a,trial=b,wins=wins)
    if n<MIN_PAIRS or len(groups)<MIN_DAYS or min(classes[k] for k in K)<MIN_CLASS:return result
    # Require evidence across sessions, all three labels, and sufficient upward calls.
    passed=(wins*2>len(groups) and b['loss']<.98*a['loss'] and b['brier']<a['brier']
        and b['accuracy']>=a['accuracy'] and b['balanced']>=a['balanced']
        and min(a['up'],b['up'])>=20 and b['precision']>=a['precision'])
    # A recent regression suspends use even if the longer window passes.
    recent={d:groups[d] for d in sorted(groups)[-5:]}
    recent_a,recent_b=measure(recent,1),measure(recent,2)
    drift=recent_b['loss']>recent_a['loss']*1.05
    result.update(eligible=bool(passed and not drift),drift=drift,
        reason='Challenger passed forward validation' if passed and not drift else
               'Recent deterioration: incumbent restored' if drift else 'Challenger has not beaten incumbent on all checks')
    return result

def daily(data):
    return gate((day,y,item.get('control46',p),item.get('trial'))
                for day,group in data.items() for item,y,p in group)

def intraday(records,now):
    return gate((r['day'],r['actual'],r.get('control46',r.get('probs')),r.get('trial45'))
                for r in first(records,now) if resolved(r,now) and r['day']<str(now.date()))

def choose(p,q,report):
    return dict(q) if report.get('eligible') and valid(q) else p

def apply_intraday(f,report):
    if not f or not valid(f.get('trial45')):return False
    f['control46']=dict(f['probs'])
    q=choose(f['probs'],f['trial45'],report)
    if q is f['probs']:return False
    f['probs']=q
    f['call']=decision(q)
    a,b=sorted(K,key=q.get,reverse=True)[:2]
    f['signal']=a if a!='side' and q[a]>=.60 and q[a]-q[b]>=.15-1e-12 else 'none'
    f['model']=f.get('model','price')+' + validated ensemble 46'
    f['promoted46']=True
    return True
