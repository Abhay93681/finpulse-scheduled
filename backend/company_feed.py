"""Small rotating company-specific RSS supplements; public feed, not exhaustive."""
import datetime as dt
import os
from contextlib import closing
from urllib.parse import quote_plus
from core import connect,now

def collect_company_news():
    import feedparser,requests
    limit=max(0,min(5,int(os.getenv('COMPANY_NEWS_BATCH_SIZE','3'))))
    if limit==0:return 'Company RSS supplement disabled'
    with closing(connect()) as c,c:
        c.execute('CREATE TABLE IF NOT EXISTS company_news_attempts(symbol TEXT PRIMARY KEY, attempted TEXT)')
        rows=c.execute("""SELECT u.symbol,u.name FROM market_universe u
          LEFT JOIN company_news_attempts a USING(symbol)
          WHERE u.name IS NOT NULL
          ORDER BY a.attempted IS NOT NULL,a.attempted,u.symbol LIMIT ?""",(limit,)).fetchall()
    count=0;errors=0
    for row in rows:
        try:
            url='https://news.google.com/rss/search?q='+quote_plus('"'+row['name']+'" stock when:2d')+'&hl=en-IN&gl=IN&ceid=IN:en'
            r=requests.get(url,timeout=12);r.raise_for_status()
            feed=feedparser.parse(r.content); fetched=now()
            articles=[(e.link,e.title,e.get('published',''),fetched) for e in feed.entries[:25] if e.get('link') and e.get('title')]
            with closing(connect()) as c,c:
                c.executemany('INSERT OR IGNORE INTO news(url,title,published,fetched) VALUES(?,?,?,?)',articles)
            count+=len(articles)
        except Exception:errors+=1
        finally:
            with closing(connect()) as c,c:c.execute('INSERT OR REPLACE INTO company_news_attempts VALUES(?,?)',(row['symbol'],now()))
    if rows and errors==len(rows):raise RuntimeError('All company RSS requests failed')
    return f'{count} supplemental headlines fetched for {len(rows)-errors}/{len(rows)} symbols'
