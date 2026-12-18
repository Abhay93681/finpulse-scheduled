import logging, os, datetime as dt
from contextlib import closing
from core import connect, now
from dotenv import load_dotenv
load_dotenv()
log=logging.getLogger(__name__)
SYMBOLS=os.getenv('STOCK_SYMBOLS','RELIANCE.NS,TCS.NS,INFY.NS,HDFCBANK.NS,ICICIBANK.NS').split(',')
def init_data():
 with closing(connect()) as c, c:
  c.executescript('''CREATE TABLE IF NOT EXISTS prices(symbol TEXT, session TEXT, close REAL, volume REAL, fetched TEXT, PRIMARY KEY(symbol,session)); CREATE TABLE IF NOT EXISTS news(url TEXT PRIMARY KEY,title TEXT, published TEXT, fetched TEXT, sentiment TEXT, score REAL); CREATE TABLE IF NOT EXISTS nav(scheme TEXT, day TEXT, value REAL, fetched TEXT, PRIMARY KEY(scheme,day));''')
def collect_prices():
 import yfinance as yf
 import math
 count=0
 for symbol in SYMBOLS:
  try:
   symbol=symbol.strip(); df=yf.Ticker(symbol).history(period='1y',interval='1d',auto_adjust=False,timeout=20)
   rows=[(symbol,str(i.date()),float(r.Close),float(r.Volume),now()) for i,r in df.iterrows() if math.isfinite(float(r.Close)) and float(r.Close)>0 and math.isfinite(float(r.Volume))]
   with closing(connect()) as c,c: c.executemany('INSERT OR REPLACE INTO prices VALUES(?,?,?,?,?)',rows)
   count+=len(rows)
  except Exception: log.exception('Price collection failed: %s',symbol)
 if not count: raise RuntimeError('No price data received')
 return f'{count} daily bars fetched (including existing rows)'
def collect_news():
 import requests,feedparser
 url=os.getenv('NEWS_RSS','https://news.google.com/rss/search?q=Indian+stock+market&hl=en-IN&gl=IN&ceid=IN:en')
 r=requests.get(url,timeout=25); r.raise_for_status(); feed=feedparser.parse(r.content)
 rows=[(e.link,e.title,e.get('published',''),now()) for e in feed.entries if e.get('link') and e.get('title')]
 if not rows: raise RuntimeError('No RSS articles received')
 with closing(connect()) as c,c: c.executemany('INSERT OR IGNORE INTO news(url,title,published,fetched) VALUES(?,?,?,?)',rows)
 return f'{len(rows)} headlines fetched'
def collect_nav():
 import requests,math
 code=os.getenv('MF_SCHEME','119551'); r=requests.get(f'https://api.mfapi.in/mf/{code}',timeout=25); r.raise_for_status()
 rows=[]
 for item in r.json()['data'][:365]:
  value=float(item['nav']); day=dt.datetime.strptime(item['date'],'%d-%m-%Y').date().isoformat()
  if math.isfinite(value) and value>0: rows.append((code,day,value,now()))
 if not rows: raise RuntimeError('No NAV data received')
 with closing(connect()) as c,c: c.executemany('INSERT OR REPLACE INTO nav VALUES(?,?,?,?)',rows)
 return f'{len(rows)} NAV observations fetched'
_model=None
def sentiment():
 global _model
 if os.getenv('ENABLE_FINBERT','false').lower()!='true': return 'Disabled; optional FinBERT setup required'
 from transformers import pipeline
 if _model is None: _model=pipeline('text-classification',model='ProsusAI/finbert',device=-1)
 with closing(connect()) as c: rows=c.execute('SELECT url,title FROM news WHERE sentiment IS NULL LIMIT 30').fetchall()
 if rows:
  results=_model([r['title'] for r in rows],truncation=True,batch_size=8)
  with closing(connect()) as c,c: c.executemany('UPDATE news SET sentiment=?,score=? WHERE url=?',[(v['label'],float(v['score']),r['url']) for r,v in zip(rows,results)])
 return f'{len(rows)} headlines classified; sentiment is not price probability'
def run_job(fn):
 started=now(); status='success'
 try: detail=fn()
 except Exception as e: status='failed'; detail=str(e); log.exception(fn.__name__)
 with closing(connect()) as c,c: c.execute('INSERT INTO jobs(name,started,finished,status,detail) VALUES(?,?,?,?,?)',(fn.__name__,started,now(),status,detail))
def overview():
 with closing(connect()) as c:
  return { 'prices':[dict(r) for r in c.execute('SELECT p.* FROM prices p JOIN (SELECT symbol,max(session) day FROM prices GROUP BY symbol) m ON p.symbol=m.symbol AND p.session=m.day ORDER BY p.symbol')], 'news':[dict(r) for r in c.execute('SELECT * FROM news ORDER BY fetched DESC,rowid DESC LIMIT 30')], 'nav':[dict(r) for r in c.execute('SELECT * FROM nav ORDER BY day DESC LIMIT 10')] }
