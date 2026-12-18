"""Research-only tuning; never replaces the forecast engine automatically."""
import json, uuid, os
from contextlib import closing
from core import connect, DB, now
from prediction_engine import bars, features, COLS

def init_optimization():
 with closing(connect()) as c,c:
  c.execute('CREATE TABLE IF NOT EXISTS optimization_runs(version TEXT PRIMARY KEY,symbol TEXT,created TEXT,report TEXT)')

def optimize():
 import optuna, joblib
 from sklearn.ensemble import RandomForestClassifier
 from sklearn.model_selection import TimeSeriesSplit
 from sklearn.metrics import brier_score_loss, accuracy_score
 init_optimization(); count=0
 for symbol,g in bars().groupby('symbol'):
  f=features(g).dropna(subset=['target']); n=len(f); cut=int(n*.8)
  if n<200: continue
  train=f.iloc[:cut-1]; test=f.iloc[cut:]
  if train.target.nunique()<2 or test.target.nunique()<2: continue
  splits=list(TimeSeriesSplit(n_splits=3,gap=1).split(train))
  if any(train.iloc[a].target.nunique()<2 for a,b in splits): continue
  def make(params): return RandomForestClassifier(**params,random_state=42,n_jobs=1)
  def objective(trial):
   params={'n_estimators':trial.suggest_int('n_estimators',50,150,step=50),'max_depth':trial.suggest_int('max_depth',2,8),'min_samples_leaf':trial.suggest_int('min_samples_leaf',3,20)}
   losses=[]
   for a,b in splits:
    tr,va=train.iloc[a],train.iloc[b]; m=make(params); m.fit(tr[COLS],tr.target.astype(int)); losses.append(brier_score_loss(va.target,m.predict_proba(va[COLS])[:,1]))
   return sum(losses)/len(losses)
  study=optuna.create_study(direction='minimize',sampler=optuna.samplers.TPESampler(seed=42)); study.optimize(objective,n_trials=max(1,min(30,int(os.getenv('OPTUNA_TRIALS','8')))),timeout=120)
  if not study.best_trials: continue
  baseline=make({'n_estimators':100,'max_depth':4,'min_samples_leaf':1}); challenger=make(study.best_params)
  def evaluate(m):
   m.fit(train[COLS],train.target.astype(int)); p=m.predict_proba(test[COLS])[:,1]; return {'brier':float(brier_score_loss(test.target,p)),'accuracy':float(accuracy_score(test.target,p>=.5))}
  base=evaluate(baseline); candidate=evaluate(challenger); version=uuid.uuid4().hex
  report={'baseline':base,'challenger':candidate,'params':study.best_params,'cv_brier':study.best_value,'trials':len(study.trials),'test_rows':len(test),'test_start':str(test.session.iloc[0]),'test_end':str(test.session.iloc[-1]),'improved_on_research_split':candidate['brier']<base['brier'],'status':'Research only; repeated historical holdout is not independent prospective evidence'}
  folder=DB.parent/'models'/'research'; folder.mkdir(parents=True,exist_ok=True); joblib.dump({'model':challenger,'features':COLS,'report':report},folder/(version+'.joblib'))
  with closing(connect()) as c,c: c.execute('INSERT INTO optimization_runs VALUES(?,?,?,?)',(version,symbol,now(),json.dumps(report)))
  count+=1
 return f'{count} research challengers evaluated; no production promotion'

def optimization_status():
 with closing(connect()) as c:
  return [{'version':r['version'],'symbol':r['symbol'],'created':r['created'],**json.loads(r['report'])} for r in c.execute('SELECT * FROM optimization_runs ORDER BY created DESC LIMIT 50')]
