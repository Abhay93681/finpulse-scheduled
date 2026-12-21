"""Headline search index and forward-only comparison against the price baseline."""
import datetime as dt
import json, math, re
from collections import defaultdict
from intelligence32 import matches, news_time
from news_intelligence import classify
from quality38 import eligible,OFF

CLASSES=('up','side','down')
NOISE=re.compile(r'\b(stock price & chart|share price (?:today|[-:]?\s*live)|stock price today|live share price|price target today|intraday tips|stocks to buy today|share price history|stock screener|technical chart|rrb ntpc|admit card)\b',re.I)
def clean(s):
    return ' '.join(re.findall(r'\w+',s.casefold()))
def key(title):
    return clean(title.rsplit(' - ',1)[0])
def usable(title):
    return bool(key(title)) and not NOISE.search(title) and not OFF.search(title)
def relevant(sym,title):
    if not eligible(sym,title) or not usable(title) or not matches(sym,title):return False
    if sym.split('.')[0]=='ITC' and re.search(r'\b(input tax credit|gst credit|ITC Hotels?)\b',title,re.I):return False
    if sym.split('.')[0]=='HDFCBANK' and re.search(r'\bHDFC (life|amc|mutual fund)\b',title,re.I) and not re.search(r'HDFC Bank',title,re.I):return False
    return True

def names(sym,name):
    from v3 import aliases
    items=aliases(sym,name)
    if sym in ('TMPV.NS','TMCV.NS'):items+=['Tata Motors']
    return {clean(x) for x in items if len(clean(x))>=3}

def lookup_for(catalogue):
    lookup=defaultdict(set)
    for r in catalogue:
        for alias in names(r['symbol'],r['name']):
            lookup[alias].add(r['symbol'].split('.')[0])
    return lookup

def tags(lookup,title):
    words=key(title).split()
    syms=set()
    for i in range(len(words)):
        for j in range(i+1,min(len(words),i+10)+1):
            syms.update(lookup.get(' '.join(words[i:j]),()))
    # Avoid matching Bank of India inside State Bank of India.
    if 'BANKINDIA' in syms:
        rest=re.sub(r'\bstate bank of india\b','',key(title))
        if not re.search(r'\b(bank of india|bankindia)\b',rest):syms.discard('BANKINDIA')
    return sorted(s for s in syms if relevant(s,title))

def index(rows,catalogue,session,now):
    lookup=lookup_for(catalogue)
    pool=[]
    for stock in (session or {}).get('rows',[]):
        for n in stock['news']:
            pool.append(dict(title=n['title'],url=n['url'],published=n['at'],method=n.get('method'),tone=n['tone']))
    groups={}
    for r in pool+rows:
        time=news_time(r['published'])
        title=r['title']
        if not time or not dt.timedelta(0)<=now-time<=dt.timedelta(hours=72):continue
        if not usable(title) or not r['url'].startswith('https://'):continue
        syms=tags(lookup,title)
        if not syms and re.search(r'\b(?:TCS|Trent|Siemens)\b',title,re.I):continue
        if not syms and re.search(r'\bsbi (mutual fund|mf)\b',title,re.I):continue
        # A shared name can match multiple listings. Never assume a specific business.
        label=(r.get('sentiment') or '').lower()
        if r.get('method')=='FinBERT':tone,method=r['tone'],'FinBERT'
        elif label in ('positive','negative','neutral') and (r.get('score') or 0)>=.8:
            tone,method=('uncertain' if label=='neutral' else label),'FinBERT'
        else:tone,method=classify(title),'Headline rules'
        k=key(title)
        candidate=dict(title=title,url=r['url'],published=time.astimezone(dt.timezone.utc).isoformat(),
                       symbols=sorted(syms),tone=tone,method=method)
        if k not in groups or (method=='FinBERT' and groups[k]['method']!='FinBERT'):groups[k]=candidate
    return sorted(groups.values(),key=lambda r:r['published'],reverse=True)[:1800]

def bucket(headlines,at):
    # Fixed at collection time. No new headlines are attached to past forecasts.
    weights={'positive':0.,'negative':0.}
    seen=set()
    for n in headlines:
        pub=news_time(n['published'])
        k=key(n['title'])
        if not pub or k in seen or not usable(n['title']):continue
        age=(at-pub).total_seconds()/3600
        if not 0<=age<=48 or n['label'] not in weights:continue
        seen.add(k)
        weights[n['label']]+=2**(-age/12)
    p,n=weights.values()
    if p+n<.35 or abs(p-n)<.35 or abs(p-n)<.4*(p+n):return 'unclear'
    return 'positive' if p>n else 'negative'

def table(c,at):
    counts={k:dict.fromkeys(CLASSES,0) for k in ('positive','negative')}
    days={k:set() for k in counts}
    pairs=[]
    for r in c.execute("""SELECT f.anchor,f.news,f.price_probs,o.actual_direction FROM adaptive_forecasts f
      JOIN adaptive_outcomes o USING(symbol,anchor) WHERE o.verified<=? AND o.verified>f.created
      AND o.actual_direction IS NOT NULL AND json_extract(f.news,'$.news33.bucket') IN ('positive','negative') ORDER BY o.verified DESC LIMIT 100000""",(at.astimezone(dt.timezone.utc).isoformat(),)):
        saved=json.loads(r['news']).get('news33',{})
        b=saved.get('bucket')
        actual=r['actual_direction']
        if b not in counts or actual not in CLASSES:continue
        counts[b][actual]+=1
        days[b].add(r['anchor'])
        if saved.get('trial'):pairs.append((r['anchor'],actual,json.loads(r['price_probs']),saved['trial']))
    model={}
    for b,row in counts.items():
        n=sum(row.values())
        model[b]=dict(samples=n,days=len(days[b]),freq={k:(v+1)/(n+3) for k,v in row.items()} if n>=30 and len(days[b])>=10 else None)
    def evaluate(i):
        if not pairs:return {}
        return dict(loss=-sum(math.log(max(1e-10,r[i][r[1]])) for r in pairs)/len(pairs),
                    accuracy=sum(max(r[i],key=r[i].get)==r[1] for r in pairs)/len(pairs))
    base,trial=evaluate(2),evaluate(3)
    periods=len({r[0] for r in pairs})
    active=bool(len(pairs)>=200 and periods>=20 and trial['loss']<base['loss']*.98 and trial['accuracy']>=base['accuracy'])
    return dict(model=model,paired=len(pairs),sessions=periods,price=base,trial=trial,qualified=active)

def experiment(headlines,at,price,report):
    b=bucket(headlines,at)
    freq=report['model'].get(b,{}).get('freq')
    return dict(bucket=b,trial={k:.85*price[k]+.15*freq[k] for k in CLASSES} if freq else None)
