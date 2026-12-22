import datetime as dt
import json,sqlite3,unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo
import numpy as np,pandas as pd
import quality48 as q
import intelligence47 as m
IST=ZoneInfo('Asia/Kolkata')
class Test48(unittest.TestCase):
    def test_warm_cache_reuses_completed_history(self):
        ix=pd.bdate_range('2025-01-01',periods=220)
        dates=[str(t.date()) for t in ix]
        day=dates[-1]
        now=dt.datetime.fromisoformat(day+'T17:00:00').replace(tzinfo=IST)
        rng=np.random.default_rng(48)
        df=pd.DataFrame(dict(Close=100*np.cumprod(1+rng.normal(0,.012,len(ix))),Volume=500000,Dividends=0,**{'Stock Splits':0}),index=ix)
        with sqlite3.connect(':memory:') as c:
            self.assertEqual(q.warm(c,day,dates[:-1],{'BEL.NS':df},at=now),0)
            self.assertEqual(q.warm(c,day,dates,{'BEL.NS':df,'STALE.NS':df.iloc[:-1],'UNSAFE.NS':df.drop(columns=['Dividends'])},at=now),1)
            self.assertEqual(q.warm(c,day,dates,{'BEL.NS':df},at=now),0)
            self.assertGreater(len(m.load(c,day,now.astimezone(dt.timezone.utc).isoformat())[0]),100)
            self.assertTrue(q.review_needed(c,day))
            with patch('intelligence47.paired',return_value={}):
                model,gates,report=q.prepare(c,day,now,False)
            self.assertIsNone(model)
            self.assertFalse(q.review_needed(c,day))
            self.assertEqual(report['pipeline'],48)
            self.assertEqual(report['symbols'],1)
    def test_metrics_only_valid_frozen_results(self):
        with sqlite3.connect(':memory:') as c:
            c.executescript("""CREATE TABLE adaptive_forecasts(symbol,anchor,created,direction,published_probs);
            CREATE TABLE adaptive_outcomes(symbol,anchor,verified,session,actual_direction,reason);""")
            p=json.dumps(dict(up=.6,down=.2,side=.2))
            def insert(s,anchor,when,checked,y,reason=None):
                c.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?)',(s,anchor,when,'up',p))
                c.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?,?,?)',(s,anchor,checked,'2026-12-22',y,reason))
            insert('BEL.NS','2026-12-21','2026-12-21T11:00:00+00:00','2026-12-22T11:00:00+00:00','up')
            insert('TCS.NS','2026-12-21','2026-12-21T11:00:00+00:00','2026-12-22T11:00:00+00:00','side')
            insert('FUTURE.NS','2026-12-21','2026-12-21T11:00:00+00:00','2026-12-23T11:00:00+00:00','up')
            insert('LATE.NS','2026-12-21','2026-12-22T09:30:00+00:00','2026-12-22T11:00:00+00:00','up')
            insert('EARLY.NS','2026-12-21','2026-12-21T11:00:00+00:00','2026-12-22T09:00:00+00:00','up')
            insert('ACTION.NS','2026-12-21','2026-12-21T11:00:00+00:00','2026-12-22T11:00:00+00:00','up','split')
            r=q.snapshot(c,dt.datetime(2026,12,22,17,tzinfo=IST))
            self.assertEqual(set(r['stocks']),{'BEL.NS','TCS.NS'})
            self.assertEqual(r['overall']['n'],2)
            self.assertEqual(r['overall']['accuracy'],.5)
            self.assertEqual(r['overall']['baseline'],.5)
            self.assertEqual(r['stocks']['BEL.NS']['upPrecision'],1.)
