"""Evidence-based research summary; no trade instructions or invented data."""
import json, os, re, datetime as dt
from contextlib import closing
from zoneinfo import ZoneInfo
from core import connect

def review(symbol):
 if not re.fullmatch(r'[A-Z0-9&_.-]{1,40}\.(NS|BO)',symbol): raise ValueError('Invalid ticker')
 with closing(connect()) as c:
  row=c.execute('SELECT payload FROM market_scores_v3 WHERE symbol=?',(symbol,)).fetchone()
 if not row or (dt.datetime.now(ZoneInfo('Asia/Kolkata')).date()-dt.date.fromisoformat(json.loads(row[0])['anchor'])).days>4:
  from market_scanner import analyze
  fresh=analyze(symbol)
  if not fresh:return {'status':'Insufficient fresh price history or training data for '+symbol,'symbol':symbol}
  row=(json.dumps(fresh),)
 d=json.loads(row[0]); age=(dt.datetime.now(ZoneInfo('Asia/Kolkata')).date()-dt.date.fromisoformat(d['anchor'])).days
 if age>4:return {'status':'Stored estimate is stale. Analyse the stock again.'}
 summary=f"Historical model accuracy {d['accuracy']:.1%}; baseline {d['baseline_accuracy']:.1%}. "
 summary+= 'Historical filter passed, but no prospective validation.' if d['eligible'] else 'Historical filter failed; insufficient predictive evidence.'
 out={'symbol':symbol,'anchor':d['anchor'],'summary':summary,'assessment':'Further research required','limitations':'No company fundamentals, company news or personal suitability assessment. Not a buy/sell recommendation.','provider':'local evidence summary'}
 # Optional existing local AI; no hosted costs and no user data sent externally.
 if os.getenv('OLLAMA_MODEL'):
  try:
   import requests
   prompt='Explain these historical stock model metrics in simple Hinglish, with uncertainty and limitations. Do not give buy/sell instructions, targets, or invent facts. No fundamentals or news supplied. Data: '+json.dumps(d)
   r=requests.post(os.getenv('OLLAMA_BASE_URL','http://localhost:11434').rstrip('/')+'/api/chat',json={'model':os.environ['OLLAMA_MODEL'],'messages':[{'role':'user','content':prompt}],'stream':False,'options':{'num_predict':200}},timeout=25);r.raise_for_status()
   out['ai_explanation']=r.json()['message']['content'];out['provider']='Ollama (unverified AI explanation)'
  except Exception:out['provider']='local evidence summary (Ollama unavailable)'
 return out
