"""On-demand public headline and delayed intraday research; not an exchange feed."""
import datetime as dt
import re
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET
from urllib.parse import quote_plus
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import requests

@lru_cache(maxsize=256)
def _fetch(symbol, bucket):
 from market_scanner import search
 matches=search(symbol.split('.')[0]); name=next((x['name'] for x in matches if x['symbol']==symbol),symbol.split('.')[0])
 def headlines():
  url='https://news.google.com/rss/search?q='+quote_plus('"'+name+'" stock when:2d')+'&hl=en-IN&gl=IN&ceid=IN:en'
  r=requests.get(url,timeout=12);r.raise_for_status(); root=ET.fromstring(r.content)
  items=[]
  for item in root.findall('./channel/item')[:25]:
   try: published=parsedate_to_datetime(item.findtext('pubDate')).astimezone(dt.timezone.utc)
   except Exception: continue
   age=(dt.datetime.now(dt.timezone.utc)-published).total_seconds()/3600
   if not 0<=age<=48:continue
   items.append({'title':item.findtext('title'),'url':item.findtext('link'),'source':item.findtext('source'),'published':published.isoformat()})
  return items
 def prices():
  import yfinance as yf
  d=yf.Ticker(symbol).history(period='5d',interval='5m',auto_adjust=False,timeout=12).dropna(subset=['Close'])
  if d.empty:raise ValueError('No intraday bars')
  last=d.iloc[-1]; stamp=d.index[-1]; earlier=d[d.index.date<stamp.date()]; prev=float(earlier.Close.iloc[-1]) if not earlier.empty else None
  return {'price':float(last.Close),'as_of':stamp.isoformat(),'previous_close':prev,'change_pct':(float(last.Close)/prev-1)*100 if prev else None}
 out={'symbol':symbol,'name':name,'news':[],'quote':None,'errors':{},'retrieved':dt.datetime.now(dt.timezone.utc).isoformat()}
 with ThreadPoolExecutor(max_workers=2) as pool:
  jobs={'news':pool.submit(headlines),'quote':pool.submit(prices)}
  for k,f in jobs.items():
   try:out[k]=f.result()
   except Exception as e:out['errors'][k]=str(e)[:180]
 return out

def research(symbol):
 if not re.fullmatch(r'[A-Z0-9&_.-]{1,40}\.(NS|BO)',symbol):raise ValueError('Invalid ticker')
 return _fetch(symbol,int(dt.datetime.now().timestamp()//300))
