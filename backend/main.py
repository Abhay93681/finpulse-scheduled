from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from core import init,status
import os
init()
app=FastAPI(title='FinPulse AI Pro – foundation')
app.add_middleware(CORSMiddleware,allow_origins=[os.getenv('CLIENT_URL','http://localhost:5173')],allow_methods=['GET','POST'],allow_headers=['*'])
@app.get('/api/system/status')
def system_status():
 from adaptive_learning import overview as adaptive_overview
 old=status(); a=adaptive_overview(limit=1)
 old['legacy_predictions']=old['predictions'];old['legacy_verified']=old['verified']
 old.update(predictions=a['total'],verified=a['verified'],correct=a['correct'],accuracy=a['accuracy'],
            model_status=('Adaptive research eligible' if a['learning']['active'] else 'Shadow testing' if a['learning']['ready'] else 'Waiting for verified adaptive outcomes'))
 return old
@app.get('/api/system/health')
def health(): return {'api':'online'}
@app.get('/api/predictions/high-confidence')
def scanner():
 from confidence import scan
 return scan()

from data_engine import init_data, overview
init_data()
@app.get('/api/data/overview')
def data_overview(): return overview()

from ai_engine import init_ai, ai_overview
from research import init_research, research_overview
init_ai(); init_research()
@app.get('/api/ai/explanations')
def explanations(): return ai_overview()
@app.get('/api/models/performance')
def performance(): return research_overview()

from prediction_engine import init_predictions, forecast_overview
init_predictions()
@app.get('/api/predictions/history')
def prediction_history(): return forecast_overview()

from continuous_learning import learning_status
@app.get("/api/learning/status")
def learning(): return learning_status()

from optimization import init_optimization, optimization_status
init_optimization()
@app.get('/api/models/optimization')
def optimization(): return optimization_status()

from funds import init_funds, fund_overview, calculate
from fastapi import Query
from typing import Literal
init_funds()
@app.get('/api/funds/compare')
def compare_funds(): return fund_overview()
@app.get('/api/funds/calculator')
def fund_calculator(kind:Literal['sip','swp','lumpsum'],amount:float=Query(gt=0,le=1e9),annual_rate:float=Query(gt=-100,le=100),months:int=Query(ge=1,le=600),initial:float=Query(default=0,ge=0,le=1e9)):
 return calculate(kind,amount,annual_rate,months,initial)

@app.get('/api/data/history')
def price_history(symbol:str=Query(default='',max_length=40)):
 from core import connect
 from contextlib import closing
 with closing(connect()) as c:
  rows=c.execute('SELECT session,close,volume FROM prices WHERE symbol=? ORDER BY session DESC LIMIT 365',(symbol,)).fetchall()
 return {'symbol':symbol,'rows':[dict(r) for r in reversed(rows)]}

from market_scanner import init_market,rankings,search,analyze
from fastapi import HTTPException
init_market()
@app.get('/api/market/rankings')
def market_rankings(): return rankings()
@app.get('/api/market/search')
def market_search(q:str=Query(default='',max_length=80)): return search(q)
@app.get('/api/market/analyze')
def market_analyze(symbol:str=Query(max_length=40)):
 try: return analyze(symbol.upper()) or {'status':'Insufficient or stale data'}
 except ValueError as e: raise HTTPException(400,str(e))
 except Exception: raise HTTPException(503,'Price provider unavailable')

@app.get('/api/funds/search')
def funds_search(q:str=Query(min_length=2,max_length=100)):
 from funds import search_funds
 try: return search_funds(q)
 except Exception: raise HTTPException(503,'Fund catalogue unavailable')
@app.post('/api/funds/load')
def funds_load(scheme:str=Query(pattern=r'^\d{1,10}$')):
 from funds import collect_funds
 try: return {'status':collect_funds([scheme])}
 except Exception: raise HTTPException(503,'NAV collection failed')

@app.get('/api/market/assistant')
def market_assistant(symbol:str=Query(max_length=40)):
 from stock_assistant import review
 try: return review(symbol.upper())
 except ValueError as e: raise HTTPException(400,str(e))
 except Exception: raise HTTPException(503,'Research unavailable; try again later')

@app.get('/api/market/live-research')
def live_research(symbol:str=Query(max_length=40)):
 from live_research import research
 try:return research(symbol.upper())
 except ValueError as e:raise HTTPException(400,str(e))

@app.get('/api/research/company')
def company_research(symbol:str=Query(max_length=40)):
 from news_intelligence import evidence
 try:return evidence(symbol.upper())
 except ValueError as e:raise HTTPException(400,str(e))
 except Exception:raise HTTPException(503,'Company research unavailable')

from forward_ledger import init_ledger,ledger
init_ledger()
@app.get('/api/predictions/forward')
def forward_history():return ledger()

from adaptive_learning import init_adaptive, overview as adaptive_overview
init_adaptive()
@app.get('/api/learning/adaptive')
def adaptive(q:str=Query(default='',max_length=80),limit:int=Query(default=100,ge=1,le=200),offset:int=Query(default=0,ge=0)):
 return adaptive_overview(q,limit,offset)
