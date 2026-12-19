"""Local, read-only ticker research. Run python backend/check34.py SBIN"""
import argparse,datetime as dt,re,json
import adaptive_learning as a
import v3,audit34
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('ticker')
    symbol=p.parse_args().ticker.upper().removesuffix('.NS')
    if not re.fullmatch('[A-Z0-9&-]{1,32}',symbol):p.error('Enter an NSE symbol')
    symbol+='.NS'
    now=a.clock().astimezone(a.IST)
    end=(now.date()-dt.timedelta(days=int(now.hour<16))).isoformat()
    ref=a.clean_bars(a.source_history('^NSEI',period='1mo'),end)
    bars=a.clean_bars(a.source_history(symbol,period='2y'),end)
    if ref.empty or bars.empty or bars.session.iloc[-1]!=ref.session.iloc[-1] or (now.date()-dt.date.fromisoformat(bars.session.iloc[-1])).days>4:
        p.error('Missing or stale data, no forecast')
    base=a.fitted_price(bars)
    if not base:p.error('Insufficient history')
    tech,long=v3.research(bars)
    print(json.dumps(dict(symbol=symbol,anchor=bars.session.iloc[-1],research='Local price estimates only. Not saved or verified.',
        estimates={1:base[1],**long},technical=tech,diagnostics=audit34.diagnostics(bars)),indent=2,allow_nan=False))
