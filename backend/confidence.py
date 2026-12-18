"""Fail-closed research scanner; no independent validation protocol yet."""
import math, datetime as dt
from contextlib import closing
from zoneinfo import ZoneInfo
from core import connect

def wilson_lower(k,n):
    if not n: return None
    z=1.959963984540054; p=k/n
    return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)

def scan():
    local=dt.datetime.now(ZoneInfo('Asia/Kolkata'))
    with closing(connect()) as c:
        rows=c.execute('''SELECT p.*,d.anchor_session,d.direction,o.correct FROM predictions p JOIN forecast_details d ON d.prediction_id=p.id LEFT JOIN outcomes o ON o.prediction_id=p.id ORDER BY p.id DESC''').fetchall()
        prices={r['symbol']:dict(r) for r in c.execute('SELECT p.* FROM prices p JOIN (SELECT symbol,max(session) s FROM prices GROUP BY symbol) m ON p.symbol=m.symbol AND p.session=m.s')}
    latest={}; history={}
    for r in rows:
        latest.setdefault(r['symbol'],r)
        if r['correct'] in (0,1) and max(r['probability'],1-r['probability'])>=.99:
            history.setdefault((r['symbol'],r['direction']),[]).append(r['correct'])
    diagnostics=[]
    for symbol,r in latest.items():
        p=max(r['probability'],1-r['probability']); h=history.get((symbol,r['direction']),[]); lower=wilson_lower(sum(h),len(h)); reasons=[]
        if p<.99: reasons.append('Estimated probability below 99%')
        if lower is None or lower<.99: reasons.append('Insufficient historical statistical evidence')
        if r['correct'] is not None: reasons.append('Already verified')
        try:
            created=dt.datetime.fromisoformat(r['created']).astimezone(local.tzinfo)
            fetched=dt.datetime.fromisoformat(prices[symbol]['fetched'])
            age=(dt.datetime.now(dt.timezone.utc)-fetched).total_seconds()
            if created.date()!=local.date() or local.weekday()>=5 or local.time()>=dt.time(9,15) or not 0<=age<=7200: reasons.append('Outside fresh pre-market window')
        except (KeyError,ValueError,TypeError): reasons.append('Freshness unavailable')
        reasons.extend(['Independent effective sample size not established','Per-model agreement, corporate-action and risk gates not validated'])
        diagnostics.append(dict(symbol=symbol,probability=p,verified_samples=len(h),correct=sum(h),nominal_wilson_lower=lower,reasons=reasons))
    return dict(opportunities=[],message='No validated high-confidence opportunity found',diagnostics=diagnostics,validation='Research only; nominal Wilson bound assumes independent observations and is not a certification.')

def scan_job():
    result=scan()
    return f"{len(result['diagnostics'])} symbols checked; 0 validated opportunities"
