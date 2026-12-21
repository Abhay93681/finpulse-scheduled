"""Public headlines only. The private daily ledger never consumes public Space files."""
import datetime as dt
import json, os, re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from intelligence32 import news_time
from quality38 import OFF

UTC = dt.timezone.utc
FOCUS = ['BEL','SBIN','TCS','INFY','RELIANCE','ICICIBANK','HDFCBANK']
NAMES = {'BEL':'"Bharat Electronics" OR "BEL shares" OR "BEL wins"','SBIN':'State Bank of India OR SBI','INFY':'Infosys','TCS':'TCS OR Tata Consultancy Services',
         'RELIANCE':'Reliance Industries','HDFCBANK':'HDFC Bank','ICICIBANK':'ICICI Bank'}

def sources():
    symbols = FOCUS + [x.strip().upper().removesuffix('.NS') for x in os.getenv('NEWS_PRIORITY','').split(',')]
    symbols = list(dict.fromkeys(x for x in symbols if re.fullmatch('[A-Z0-9&-]{2,24}',x)))[:16]
    for s in symbols:
        yield s,'https://news.google.com/rss/search',dict(q='('+NAMES.get(s,s)+') (stock OR shares OR profit OR order) when:2d',hl='en-IN',gl='IN',ceid='IN:en')
    yield 'India','https://news.google.com/rss/search',dict(q='(NSE OR BSE) Indian stocks when:1d',hl='en-IN',gl='IN',ceid='IN:en')
    for k,terms in [('Results','("net profit" OR "quarterly earnings" OR "profit warning")'),('Contracts','("wins order" OR "secures contract" OR "letter of award")'),('Regulators','("RBI fines" OR "SEBI penalty" OR "USFDA approval" OR "rating downgraded")')]:
        yield k,'https://news.google.com/rss/search',dict(q=terms+' (NSE OR BSE OR shares OR India) when:1d',hl='en-IN',gl='IN',ceid='IN:en')
    for label,terms in [('Guidance','"raises guidance" OR "cuts guidance" OR "profit warning"'),
                        ('Credit','"rating upgraded" OR "rating downgraded" OR "loan default"'),
                        ('Approvals','"USFDA" OR "regulatory approval" OR "warning letter"')]:
        yield label,'https://news.google.com/rss/search',dict(q='('+terms+') (NSE OR BSE OR shares) India when:1d',hl='en-IN',gl='IN',ceid='IN:en')
    # Optional providers have a small hourly budget on the news runner.
    if os.getenv('GITHUB_ACTIONS') and (os.getenv('HF_DATASET') or os.getenv('FP_NEWS_SLOT','').startswith('37 ')):return
    yield 'Yahoo','https://feeds.finance.yahoo.com/rss/2.0/headline',dict(s=symbols[dt.datetime.now(UTC).hour%len(symbols)]+'.NS',region='IN',lang='en-IN')
    yield 'GDELT','https://api.gdeltproject.org/api/v2/doc/doc',dict(query='("Indian stocks" OR "Indian shares" OR "State Bank of India" OR "Tata Consultancy Services") sourcelang:english',mode='artlist',format='json',timespan='6h',sort='datedesc',maxrecords=20)

def valid(items,now):
    found={}
    for r in items:
        try:
            title=' '.join(r['title'].split())[:400]
            t=news_time(r['published'])
            link=r['url'].strip()
            u=urlsplit(link)
            if not title or OFF.search(title) or u.scheme!='https' or not u.hostname or u.username or len(link)>2048:continue
            if not t or not dt.timedelta(0)<=now-t<=dt.timedelta(hours=48):continue
            key=re.sub(r'\W+',' ',title.rsplit(' - ',1)[0].lower()).strip()
            if key:found.setdefault(key,dict(title=title,url=link,published=t.astimezone(UTC).isoformat(),source=r['source']))
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError):continue
    return sorted(found.values(),key=lambda r:r['published'],reverse=True)

def fetch(spec):
    import requests
    tag,url,params=spec
    try:
        try:
            response=requests.get(url,params=params,timeout=(4,9))
        except requests.Timeout:
            if tag!='GDELT':raise
            import time
            time.sleep(5)
            response=requests.get(url,params=dict(params,timespan='3h',maxrecords=12),timeout=(4,12))
        if tag in ('Yahoo','GDELT') and response.status_code==429:return tag,'HTTP 429 · using RSS',[]
        if not response.ok:return tag,'HTTP '+str(response.status_code),[]
        if tag=='GDELT':
            items=[dict(title=x.get('title'),url=x.get('url'),published=x.get('seendate'),source='GDELT')
                   for x in response.json()['articles']]
        else:
            import feedparser
            parsed=feedparser.parse(response.content)
            if parsed.bozo and not parsed.entries:return tag,'Invalid RSS',[]
            items=[dict(title=x.get('title'),url=x.get('link'),published=x.get('published') or x.get('updated'),
                        source='Yahoo RSS' if tag=='Yahoo' else 'Google News RSS') for x in parsed.entries[:60]]
        rows=valid(items,dt.datetime.now(UTC))
        return tag,str(len(rows))+' recent',rows
    except Exception as exc:return tag,type(exc).__name__,[]

def collect():
    with ThreadPoolExecutor(max_workers=3) as pool:result=list(pool.map(fetch,sources()))
    at=dt.datetime.now(UTC)
    status={tag:msg for tag,msg,_ in result}
    for source in ('Yahoo','GDELT'):
        status.setdefault(source,'Scheduled pause · using RSS')
    print('News sources',status)
    return dict(at=at.isoformat(),status=status,news=valid([r for _,_,items in result for r in items],at))

def ingest(c,packet):
    rows=[(r['url'],r['title'],r['published'],packet['at']) for r in packet['news'] if r['source']!='GDELT']
    # GDELT timestamps are observation times, so use them for display only.
    return c.executemany('INSERT OR IGNORE INTO news(url,title,published,fetched) VALUES(?,?,?,?)',rows).rowcount

if __name__=='__main__':
    from huggingface_hub import HfApi
    from publish_dashboard import SPACE
    import feeds43
    old=feeds43.previous(SPACE,os.environ['SPACE_TOKEN'])
    packet=feeds43.merge(old,dt.datetime.now(UTC),fetch,sources,valid)
    print('Source checks',packet['status'],'cached',packet['retained'])
    if not packet['news']:raise RuntimeError('No recent stories. Keeping previous feed.')
    api=HfApi(token=os.environ['SPACE_TOKEN'])
    api.upload_file(repo_id=SPACE,repo_type='space',path_in_repo='pulse37.json',
        path_or_fileobj=json.dumps(packet,ensure_ascii=False).encode(),commit_message='Refresh public news')
