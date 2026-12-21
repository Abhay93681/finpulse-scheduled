"""Coverage counters and secondary feeds for the scheduled dashboard."""
import datetime as dt
import math,os,json
from pathlib import Path

def capacity():
    if os.getenv('FP_BROAD')=='1':
        from contextlib import closing
        from core import connect
        with closing(connect()) as db:return max(120,db.execute('SELECT count(*) FROM market_universe').fetchone()[0])
    try:return max(120,min(500,int(os.getenv('FP_DAILY_LIMIT') or 120)))
    except ValueError:return 120

def arrange(rows):
    # Stable within each tier, preserving oldest first rotation order.
    names=['SBIN.NS','TCS.NS','BEL.NS','RELIANCE.NS','INFY.NS','HDFCBANK.NS','ICICIBANK.NS']
    names[:0]=list(t.strip().upper().removesuffix('.NS')+'.NS' for t in os.getenv('DAILY_PRIORITY','').split(',')[:20])
    order={key:i for i,key in reversed(list(enumerate(names)))}
    return sorted(rows,key=lambda row:order.get(row['symbol'],100))

def status(c,state,stocks,catalogue):
    known={r['symbol'] for r in catalogue}
    state['universe']=len(known)
    anchor=state['anchor']
    failed={r[0]:r[1] for r in c.execute("SELECT symbol,detail FROM adaptive_attempts WHERE anchor=? AND kind='record' AND status='unavailable'",(anchor,))}
    have={r['symbol']:r for r in stocks}
    def reason(sym):
        if sym in have:return 'Recorded'
        if sym not in failed:return 'Outside this batch'
        detail=failed[sym]
        if 'Bulk history' in detail:return 'Archive gap or individual feed limit'
        if 'bar unavailable' in detail:return 'Missing completed close'
        if 'Insufficient' in detail:return 'Insufficient history or classes'
        if 'Time limit' in detail or 'budget' in detail:return 'Time budget reached'
        return 'Data or model error'
    coverage={h:sum(h in r['horizons'] for r in stocks) for h in [1,5,20]}
    performance={}
    for s,n,correct in c.execute("""SELECT symbol,count(*),sum(correct) FROM adaptive_outcomes
        WHERE actual_direction IS NOT NULL GROUP BY symbol"""):
        performance[s]=dict(n=n,accuracy=correct/n)
    attempted=c.execute('SELECT count(*) FROM fp_rotation JOIN market_universe USING(symbol) WHERE attempted=?',(anchor,)).fetchone()[0]
    return dict(target=math.ceil(.99*len(known)),attempted=attempted,performance=performance,counts=coverage,listed=len(known),scored=len(set(have)&known),
        reasons={sym:reason(sym) for sym in sorted(set(failed)|{'BEL.NS','TCS.NS','SBIN.NS'})},
        unresolved=c.execute("""SELECT count(*) FROM adaptive_forecasts f LEFT JOIN adaptive_outcomes o USING(symbol,anchor)
            WHERE f.anchor<? AND o.symbol IS NULL""",(anchor,)).fetchone()[0])

def amfi(text,today):
    rows={}
    for line in text.splitlines():
        p=[s.strip() for s in line.split(';')]
        if len(p) not in (6,8) or not p[0].isdigit() or not p[3]:continue
        try:
            nav=float(p[-2])
            day=dt.datetime.strptime(p[-1],'%d-%b-%Y').date()
        except (ValueError,OverflowError):continue
        if not math.isfinite(nav) or nav<=0 or day>today:continue
        if p[0] not in rows or rows[p[0]][3]<day.isoformat():
            rows[p[0]]=[p[0],' · '.join([p[3]]+p[4:-2]),nav,day.isoformat()]
    return list(rows.values())

def publish_funds(folder):
    import requests
    now=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30)))
    rows=[]
    try:
        r=requests.get('https://portal.amfiindia.com/spages/NAVAll.txt',timeout=18)
        r.raise_for_status()
        rows=amfi(r.content.decode('utf-8-sig',errors='replace'),now.date())
        if len(rows)<100:raise ValueError('Partial file')
    except Exception as exc:
        print('AMFI report unavailable',type(exc).__name__)
        rows=[]
    if not rows:
        print('Keeping any previously published NAV file with its original dates')
        return
    (Path(folder)/'nav35.json').write_text(json.dumps(dict(at=now.isoformat(),rows=rows),ensure_ascii=False),encoding='utf8')
    print('AMFI schemes',len(rows))
