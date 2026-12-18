"""Replay verified, prospectively captured features into a research-only online model."""
from contextlib import closing
import json, os, math
from core import connect, now

FEATURES = ('r1','r5','ma','vol')

def init_learning():
    with closing(connect()) as c, c:
        c.executescript('''CREATE TABLE IF NOT EXISTS learning_features(prediction_id INTEGER PRIMARY KEY, features TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS learning_runs(id INTEGER PRIMARY KEY, created TEXT, report TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS learning_features_immutable BEFORE UPDATE ON learning_features BEGIN SELECT RAISE(ABORT,'immutable features'); END;
        CREATE TRIGGER IF NOT EXISTS learning_features_no_delete BEFORE DELETE ON learning_features BEGIN SELECT RAISE(ABORT,'immutable features'); END;''')

def learn_verified():
    if os.getenv('AUTO_LEARNING','true').lower() != 'true':
        return 'Learning disabled'
    from river import linear_model, preprocessing, drift
    with closing(connect()) as c:
        rows = c.execute('''SELECT p.id,p.symbol,p.created,p.probability,f.features,d.anchor_close,r.actual_close,o.verified,r.actual_session
          FROM predictions p JOIN learning_features f ON f.prediction_id=p.id
          JOIN forecast_details d ON d.prediction_id=p.id JOIN outcomes o ON o.prediction_id=p.id
          JOIN forecast_results r ON r.prediction_id=p.id ORDER BY o.verified,p.id''').fetchall()
    models, detectors, pending = {}, {}, {}
    count = correct = 0; brier = 0.; alerts = []; evaluated = 0
    # Replay in event order; predict before learning and only use labels verified before forecast creation.
    events = sorted([(r['created'],0,r) for r in rows]+[(r['verified'],1,r) for r in rows], key=lambda e:(e[0],e[1],e[2]['id']))
    for _,kind,r in events:
        s=r['symbol']; x=json.loads(r['features'])
        if set(x)!=set(FEATURES) or not all(math.isfinite(v) for v in x.values()): continue
        if s not in models:
            models[s]=preprocessing.StandardScaler() | linear_model.LogisticRegression()
            detectors[s]=drift.ADWIN()
        model=models[s]
        if kind==0:
            pending[r['id']]=float(model.predict_proba_one(x).get(True,.5))
        else:
            y=bool(r['actual_close']>r['anchor_close']); p=pending.pop(r['id'],None)
            if p is not None:
                error=int((p>=.5)!=y); correct+=1-error; evaluated+=1; brier+=(p-int(y))**2
                detectors[s].update(error)
                if detectors[s].drift_detected: alerts.append({'symbol':s,'prediction_id':r['id']})
            model.learn_one(x,y); count+=1
    report={'learned':count,'evaluated':evaluated,'accuracy':correct/evaluated if evaluated else None,'brier':brier/evaluated if evaluated else None,'drift_alerts':alerts,'status':'Research only; no production promotion','symbols':len(models)}
    with closing(connect()) as c,c:
        last=c.execute('SELECT report FROM learning_runs ORDER BY id DESC LIMIT 1').fetchone()
        encoded=json.dumps(report,sort_keys=True)
        if not last or last[0]!=encoded: c.execute('INSERT INTO learning_runs(created,report) VALUES(?,?)',(now(),encoded))
    return f'{count} verified examples replayed; {len(alerts)} drift alerts; research only'

def learning_status():
    with closing(connect()) as c:
        row=c.execute('SELECT created,report FROM learning_runs ORDER BY id DESC LIMIT 1').fetchone()
        eligible=c.execute('SELECT count(*) FROM learning_features f JOIN outcomes o ON o.prediction_id=f.prediction_id').fetchone()[0]
    return {'eligible':eligible,'last_run':row['created'] if row else None, **(json.loads(row['report']) if row else {'learned':0,'evaluated':0,'accuracy':None,'brier':None,'drift_alerts':[],'status':'Waiting for verified feature snapshots'})}
