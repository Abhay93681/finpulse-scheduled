import os, sqlite3, datetime as dt
from pathlib import Path
DB=Path(os.getenv('FINPULSE_DB',str(Path(__file__).parent/'finpulse.db')))
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def connect():
 c=sqlite3.connect(DB,timeout=30); c.row_factory=sqlite3.Row; return c
def init():
 with connect() as c:
  c.executescript('''PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, name TEXT, started TEXT, finished TEXT, status TEXT, detail TEXT); CREATE TABLE IF NOT EXISTS heartbeat(id INTEGER PRIMARY KEY CHECK(id=1), updated TEXT); CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY, symbol TEXT, created TEXT, horizon TEXT, probability REAL, model_version TEXT); CREATE TABLE IF NOT EXISTS outcomes(prediction_id INTEGER PRIMARY KEY REFERENCES predictions(id), verified TEXT, correct INTEGER CHECK(correct IN (0,1))); CREATE TRIGGER IF NOT EXISTS immutable_prediction BEFORE UPDATE ON predictions BEGIN SELECT RAISE(ABORT,'immutable'); END; CREATE TRIGGER IF NOT EXISTS no_delete_prediction BEFORE DELETE ON predictions BEGIN SELECT RAISE(ABORT,'immutable'); END;''')
def status():
 with connect() as c:
  h=c.execute('SELECT updated FROM heartbeat WHERE id=1').fetchone(); n=c.execute('SELECT count(*) FROM predictions').fetchone()[0]; v,k=c.execute('SELECT count(*),coalesce(sum(correct),0) FROM outcomes').fetchone(); jobs=[dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT 20')]
 online=bool(h and (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(h[0])).total_seconds()<150)
 return dict(worker_online=online,last_heartbeat=h[0] if h else None,predictions=n,verified=v,correct=k,accuracy=k/v if v else None,model_status='Not yet validated',high_confidence=[],jobs=jobs)
