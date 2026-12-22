"""Forward-only daily headline experiment, measured on matched symbols and dates."""
import datetime as dt
import json,math,re
from news33 import key,usable,CLASSES
from intelligence32 import news_time

def import_cache(c,state,at):
    rows=[]
    for batch in state.get('feeds',{}).values():
        checked=news_time(batch.get('checked'))
        if not checked or checked>at:continue
        for n in batch.get('news',[]):
            pub=news_time(n.get('at'))
            if not pub or not at-dt.timedelta(hours=48)<=pub<=checked:continue
            if not n.get('url','').startswith('https://') or not usable(n.get('title','')):continue
            rows.append((n['url'],n['title'],pub.isoformat(),at.astimezone(dt.timezone.utc).isoformat()))
    return c.executemany('INSERT OR IGNORE INTO news(url,title,published,fetched) VALUES(?,?,?,?)',rows).rowcount

def event(title):
    t=key(title)
    if re.search(r'\b(?:profit|revenue|earnings|pat) (?:rises|jumps|grows|surges|climbs|increases)\b.*\b(?:cuts?|lowers?|slashes?|reduces?) (?:eps|guidance|outlook|estimates?)\b',t):return 'mixed',0
    if re.search(r'\b(no|never|fails?|failed|unlikely|denied|fake|denial|if|unverified|reportedly|would|might|eyes|seeks|proposed|without|rumou?rs?|might|not|may|could|denies|expected|likely|considering|plans to|reportedly|target price|preview|forecast|estimates?|unconfirmed|no evidence)\b',t) or '?' in title:return 'uncertain',0
    t=re.sub(r'\b(profit|earnings|pat) (?:has |is )?(?:increased|jumped|rose|surged|grew|jump|rise|growth|surge|soars|soared)\b',r'\1 rises',t)
    t=re.sub(r'\b(profit|earnings|pat) (?:has |is )?(?:declined|fell|fall|drop|dropped|slumped|plunged|slides|slumps|plunges|decline)\b',r'\1 falls',t)
    if re.search(r'\b(?:tax demand|show cause|penalty order|court order|restraining order|order to pay|fraud allegations?|appeal against|set aside|withdrawn|reversed|in talks|aims to|subject to)\b',t):return 'uncertain',0
    if re.search(r'\b(?:order book|buy order|sell order|stop loss|purchase order cancelled|profit booking|consensus|analysts?|brokerage|price target|speculation|clarifies|denies|refutes|outlook unchanged)\b',t):return 'uncertain',0
    tests=[
        ('credit',r'(?:crisil|icra|care ratings) upgrades (?:\w+ ){0,5}rating',r'(?:crisil|icra|care ratings) downgrades (?:\w+ ){0,5}rating'),
        ('earnings',r'(?:net profit|pat) (?:increased|grew|jumped|rose) by',r'(?:reports|posts) (?:a )?(?:net )?loss of|(?:net profit|pat) (?:halves|tumbles|plummets)'),
        ('regulatory',r'(?:secures|obtains) (?:\w+ ){0,3}approval',r'(?:rbi|sebi) (?:levies|imposes) (?:a )?(?:\w+ ){0,5}penalty'),
        ('earnings',r'(?:reports|posts) (?:a )?(?:rise|jump|increase|growth) in (?:net )?profit|returns to profit|turns profitable|loss (?:narrows|shrinks)',r'(?:reports|posts) (?:a )?(?:drop|decline|fall) in (?:net )?profit|swings to (?:a )?loss|loss widens'),
        ('order',r'(?:awarded|signs|signed|clinches) (?:\w+ ){0,6}(?:contract|deal)|receives letter of award',r'contract (?:cancelled|terminated)|loses (?:\w+ ){1,4}contract'),
        ('regulatory',r'(?:usfda|fda) (?:clears|approves)|approval granted',r'(?:sebi|rbi) fines|receives (?:an? )?(?:usfda|fda) warning letter|licen[cs]e suspended'),
        ('earnings',r'(?:net profit|profit|pat|earnings) (?:up|rises|surges|jumps|grows|doubles|increases|climbs)',r'(?:net profit|profit|pat|earnings) (?:down|falls|slips|drops|declines|shrinks)|posts net loss'),
        ('order',r'(?:wins|won|secures|secured|bags|bagged|receives|received) (?:\w+ ){0,7}(?:contract|orders?|deal)',r'loses (?:a )?(?:contract|order)|order (?:cancelled|cancellation)'),
        ('guidance',r'(?:raises|lifts) (?:\w+ ){0,2}(?:guidance|outlook)',r'(?:cuts|lowers) (?:\w+ ){0,2}(?:guidance|outlook)|profit warning'),
        ('regulatory',r'(?:gets|receives|wins) (?:\w+ ){0,4}approval',r'penalty imposed|imposes penalty|regulatory penalty|licen[cs]e revoked|loan default'),
        ('credit',r'credit rating upgraded',r'credit rating downgraded')]
    hits=[(name,sign) for name,pos,neg in tests for sign,pat in [(1,pos),(-1,neg)] if re.search(r'\b(?:'+pat+r')\b',t)]
    if len({s for _,s in hits})!=1:return 'uncertain',0
    if re.search(r'\b(but|despite|however|misses|though|yet)\b',t):return 'mixed',0
    return hits[0]

def evidence(items,at):
    # Cap one contribution per event family and direction to limit syndication.
    weights={}
    for n in items:
        pub=news_time(n.get('published'))
        if not pub or not at-dt.timedelta(hours=48)<=pub<=at or not usable(n['title']):continue
        family,sign=event(n['title'])
        if not sign:continue
        if n.get('label')==('negative' if sign>0 else 'positive'):continue
        k=(family,sign)
        weights[k]=max(weights.get(k,0),2**(-(at-pub).total_seconds()/43200))
    sides={s for _,s in weights}
    raw=sum(v*s for (_,s),v in weights.items())
    reason='conflicting events' if len(sides)>1 else 'no clear event' if not weights else 'old evidence' if abs(raw)<.25 else 'eligible'
    return dict(strength=round(max(-1,min(raw,1)),5) if reason=='eligible' else 0,
                reason=reason,events=[k+(' +' if s>0 else ' −') for k,s in weights])

def adjust(price,delta):
    w={k:price[k]*math.exp(delta*sign) for k,sign in [('up',1),('side',0),('down',-1)]}
    return {k:v/sum(w.values()) for k,v in w.items()}

def fit(rows):
    # Regularized multinomial offset. Rows are earlier resolved forecasts only.
    if len(rows)<30 or len({x[0] for x in rows})<5 or len({x[2] for x in rows})<3:return None
    if min(sum(r[3]*s>0 for r in rows) for s in (-1,1))<5:return None
    beta=0.
    for _ in range(8):
        g,h=12*beta,12.
        for day,price,actual,x,*_ in rows:
            p=adjust(price,beta*x)
            mean=p['up']-p['down']
            g+=x*(mean-{'up':1,'down':-1,'side':0}[actual])
            h+=x*x*(p['up']+p['down']-mean*mean)
        new=min(.25,max(0.,beta-g/h))
        if abs(new-beta)<1e-7:break
        beta=new
    return beta

def evaluate(rows,idx):
    if not rows:return {}
    def loss(row):return -math.log(max(row[idx][row[2]],1e-12))
    n=len(rows)
    return dict(loss=sum(map(loss,rows))/n,
      brier=sum(sum((r[idx][k]-int(r[2]==k))**2 for k in CLASSES) for r in rows)/n,
      accuracy=sum(max(CLASSES,key=r[idx].get)==r[2] for r in rows)/n)

def report(c,at):
    rows=[]
    for r in c.execute("""SELECT f.anchor,f.news,f.price_probs,o.actual_direction FROM adaptive_forecasts f
        JOIN adaptive_outcomes o USING(symbol,anchor)
        WHERE o.actual_direction IS NOT NULL AND json_extract(f.news,'$.event36.strength')!=0 AND o.verified>f.created AND o.verified<?
        ORDER BY o.verified DESC,f.symbol LIMIT 100000""",(at.astimezone(dt.timezone.utc).isoformat(),)):
        e=json.loads(r['news']).get('event36',{})
        if e.get('strength'):rows.append((r['anchor'],json.loads(r['price_probs']),r['actual_direction'],e['strength'],e.get('trial')))
    beta=fit(rows)
    paired=[r for r in rows if r[4]]
    days=len(set(r[0] for r in paired))
    base,trial=evaluate(paired,1),evaluate(paired,4)
    ready=bool(beta and len(paired)>=200 and days>=20 and trial['loss']<base['loss']*.98
               and trial['brier']<base['brier'] and trial['accuracy']>=base['accuracy'])
    return dict(samples=len(rows),days=len({x[0] for x in rows}),beta=beta,paired=len(paired),sessions=days,
                price=base,trial=trial,qualified=ready)

def freeze(items,at,price,report):
    e=evidence(items,at)
    from impact39 import make_trial
    trial39=make_trial(price,items,at)
    e['version']=40
    e['preview39']=trial39['after'] if trial39['strength'] else None
    beta=report['beta']
    e.update(at=at.isoformat(),base=price,trial=adjust(price,beta*e['strength']) if beta and e['strength'] else None)
    return e
