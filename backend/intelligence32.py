"""Intraday research extensions. Features are frozen before settlement."""
import datetime as dt
import os, re, math
from collections import defaultdict
from statistics import median
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

# Stable research watchlist, independent of changing index membership.
GROUPS={
'Banks':'SBIN HDFCBANK ICICIBANK AXISBANK KOTAKBANK INDUSINDBK BANKBARODA CANBK PNB IDFCFIRSTB FEDERALBNK AUBANK BANDHANBNK UNIONBANK BANKINDIA',
'Financial services':'BAJFINANCE BAJAJFINSV SBILIFE HDFCLIFE ICICIPRULI SHRIRAMFIN CHOLAFIN PFC RECLTD HDFCAMC BSE MUTHOOTFIN LICI',
'IT':'TCS INFY WIPRO HCLTECH TECHM LTM PERSISTENT COFORGE MPHASIS OFSS KPITTECH',
'Energy':'RELIANCE ONGC BPCL IOC HINDPETRO GAIL OIL PETRONET',
'Utilities':'NTPC POWERGRID TATAPOWER ADANIPOWER ADANIGREEN JSWENERGY NHPC SJVN',
'Healthcare':'SUNPHARMA DRREDDY CIPLA DIVISLAB APOLLOHOSP LUPIN AUROPHARMA TORNTPHARM ZYDUSLIFE ALKEM MAXHEALTH',
'Consumer':'ITC HINDUNILVR NESTLEIND BRITANNIA TATACONSUM DABUR MARICO GODREJCP COLPAL VBL UBL',
'Automobiles':'MARUTI M&M BAJAJ-AUTO EICHERMOT HEROMOTOCO TVSMOTOR ASHOKLEY BOSCHLTD MOTHERSON BALKRISIND',
'Metals':'TATASTEEL HINDALCO JSWSTEEL VEDL JINDALSTEL NMDC SAIL HINDZINC',
'Industrials':'LT BEL HAL SIEMENS ABB BHEL CUMMINSIND CGPOWER MAZDOCK BHARATFORG',
'Materials':'ULTRACEMCO GRASIM AMBUJACEM ACC SHREECEM ASIANPAINT PIDILITIND',
'Telecom':'BHARTIARTL INDUSTOWER IDEA',
'Other':'ADANIENT ADANIPORTS TITAN TRENT DMART DLF GODREJPROP IRCTC INDIGO INDIHOTEL NAUKRI ETERNAL'
}
SECTOR={s:g for g,items in GROUPS.items() for s in items.split()}
LABELS=('down','side','up')
def matches(s,title):
    s=s.split('.')[0]
    if s=='NTPC' and re.search(r'\b(rrb|railway recruitment|admit card|answer key|exam|syllabus|cut.?off marks|cen \d+)',title,re.I):return False
    if s=='SBIN' and re.search(r'\bSBI\s+(mutual fund|mf\b|life|cards?|securities|general insurance|funds management|ETF)',title,re.I) and not re.search(r'state bank of india',title,re.I):return False
    return not re.search(r'\b(job vacancies|recruitment exam|hall ticket|share price live|live share price)\b',title,re.I)

def news_time(x):
    try:
        t=parsedate_to_datetime(x)
    except (ValueError,TypeError,OverflowError):
        try:t=dt.datetime.fromisoformat(x)
        except (TypeError,ValueError):return None
    return t if t.tzinfo else None

def recent(items,now):
    found={}
    for r in items:
        t=news_time(r.get('published'))
        key=' '.join(r['title'].casefold().split())
        if t and dt.timedelta(0)<=now-t<=dt.timedelta(hours=72) and r['url'].startswith('https://'):
            if key not in found or found[key][0]<t:found[key]=(t,r)
    return [r for t,r in sorted(found.values(),key=lambda pair:pair[0],reverse=True)[:60]]

def fund_snapshot(previous,now):
    import requests
    from funds import metrics
    codes=list(dict.fromkeys(c.strip() for c in (os.getenv('MF_SCHEMES') or '119551,120503,122639,120716,120465,118989,119598,120505').split(',') if re.fullmatch(r'\d{4,9}',c.strip())))[:20]
    def one(code):
        try:
            r=requests.get('https://api.mfapi.in/mf/'+code,timeout=9)
            r.raise_for_status()
            data=r.json()
            if str(data['meta']['scheme_code'])!=code:raise ValueError('Wrong scheme')
            nav={}
            for item in data['data']:
                day=dt.datetime.strptime(item['date'],'%d-%m-%Y').date()
                value=float(item['nav'])
                if day<=now.date() and math.isfinite(value) and value>0:nav[str(day)]=value
            if not nav:raise ValueError('No NAV')
            return dict(scheme=code,name=data['meta']['scheme_name'],category=data['meta'].get('scheme_category'),**metrics(sorted(nav.items())))
        except Exception as e:
            print('NAV unavailable',code,type(e).__name__)
    cached={r['scheme']:r for r in previous.get('items',[])}
    with ThreadPoolExecutor(max_workers=2) as pool:got=list(pool.map(one,codes))
    return dict(at=now.isoformat(),requested=len(codes),items=[dict(r or cached[k],cached=not bool(r)) for k,r in zip(codes,got) if r or k in cached])

def context(rows,indices):
    # Never use a quote newer than the forecast creation time. Compare peers at the same bar.
    bytime=defaultdict(list)
    for r in rows:
        f=r['forecast']
        if f and r['sector']!='Other':bytime[(r['sector'],f['asof'])].append(f['move'])
    for r in rows:
        f=r['forecast']
        if not f:continue
        peers=bytime[(r['sector'],f['asof'])]
        g=[i['move'] for i in indices if i['name']!='Nifty 50' and 0<=(dt.date.fromisoformat(f['day'])-dt.date.fromisoformat(i['day'])).days<=4]
        nifty=next((i['move'] for i in indices if i['name']=='Nifty 50' and i['day']==f['day']),None)
        sector=median(peers) if len(peers)>=3 else None
        balance=sum({'positive':1,'negative':-1}.get(x['tone'],0) for x in r['news'])
        f.update(sectorMove=sector,nifty=nifty,globalMove=median(g) if g else None,balance=balance)
        f['features']=[*(f['probs'][k] for k in LABELS),f['move'],f['sigma'],math.log1p(f['volume']),
          int(f['asof'][11:13])*60+int(f['asof'][14:16]),sector or 0,int(sector is not None),
          nifty or 0,int(nifty is not None),f['globalMove'] or 0,len(g),balance,len(r['news']),int(r['feed'])]

def score(pairs,key):
    if not pairs:return {}
    return dict(accuracy=sum(max(r[key],key=r[key].get)==r['actual'] for r in pairs)/len(pairs),
        loss=-sum(math.log(max(1e-9,r[key][r['actual']])) for r in pairs)/len(pairs))

def learn(records,rows,day,now=None):
    import intraday45,autopilot46
    from collections import Counter
    now=now or dt.datetime.fromisoformat(day+'T00:00:00').replace(tzinfo=intraday45.IST)
    train=[r for r in intraday45.first(records,now) if r['day']<day and intraday45.resolved(r,now)
        and isinstance(r.get('features'),list) and len(r['features'])==16 and all(math.isfinite(x) for x in r['features'])]
    recent=set(sorted({r['day'] for r in train})[-60:])
    train=[r for r in train if r['day'] in recent]
    dates=len(recent)
    paired=[r for r in train if intraday45.valid(r.get('base')) and intraday45.valid(r.get('shadow'))]
    base,alt=score(paired,'base'),score(paired,'shadow')
    sessions=len({r['day'] for r in paired})
    policy=autopilot46.gate((r['day'],r['actual'],r['base'],r['shadow']) for r in paired)
    eligible=policy['eligible']
    model=None
    if len(train)>=150 and dates>=5 and min(sum(r['actual']==k for r in train) for k in LABELS)>=20:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        try:
            model=make_pipeline(StandardScaler(),LogisticRegression(C=.08,max_iter=400))
            sizes=Counter(r['day'] for r in train)
            model.fit([r['features'] for r in train],[r['actual'] for r in train],
                logisticregression__sample_weight=[len(train)/dates/sizes[r['day']] for r in train])
        except Exception as exc:
            model=None;eligible=False
            print('Context fit failed; using price neighbours',type(exc).__name__)

    for r in rows:
        f=r['forecast']
        if not f:continue
        f['base']=f['probs'].copy()
        if model and len(f.get('features',[]))==16:
            f['shadow']=dict(zip(model.classes_,map(float,model.predict_proba([f['features']])[0])))
            if eligible:f['probs']=f['shadow']
        p=f['probs']
        first,second=sorted(p,key=p.get,reverse=True)[:2]
        f['call']=first if p[first]>p[second] else 'tie'
        f['signal']=first if first!='side' and p[first]>=.60 and p[first]-p[second]>=.15 else 'none'
        f['model']='Context v1' if eligible and model else 'Price neighbours'
    return dict(samples=len(train),dates=dates,pairs=len(paired),sessions=sessions,baseline=base,challenger=alt,
        stage='Context model' if model and eligible else 'Shadow testing' if model else 'Collecting outcomes')

def finbert(cache):
    """Optional after-close inference. Preserve headline rules when unavailable."""
    if os.getenv('ENABLE_FINBERT','').lower()!='true':return
    pending=[n for entry in cache.values() for n in entry['news'] if n.get('method')!='FinBERT'][:180]
    if not pending:return
    try:
        from transformers import pipeline
        model=pipeline('text-classification',model='ProsusAI/finbert',device=-1)
        output=model([n['title'] for n in pending],batch_size=8,truncation=True,max_length=128)
        for n,p in zip(pending,output):
            if p['score']>=.8 and p['label'] in ('positive','negative','neutral'):
                n.update(method='FinBERT',tone=p['label'] if p['label']!='neutral' else 'uncertain')
    except Exception as e:print('FinBERT fallback to rules',type(e).__name__)
