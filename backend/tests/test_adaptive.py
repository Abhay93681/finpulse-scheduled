import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import numpy as np
import pandas as pd
import core
from data_engine import init_data
from market_scanner import init_market
from forward_ledger import init_ledger,ledger
import adaptive_learning as a

UTC=dt.timezone.utc
T0=dt.datetime(2026,12,18,11,0,tzinfo=UTC)
T1=dt.datetime(2026,12,21,11,0,tzinfo=UTC)

class PipelineTests(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory()
    self.time_patch=patch.object(a,'clock',return_value=T1);self.time_patch.start()
    self.old=core.DB;core.DB=Path(self.tmp.name)/'test.db'
    core.init();init_data();init_market();init_ledger();a.init_adaptive()
    rng=np.random.default_rng(10)
    dates=pd.bdate_range(end='2026-12-18',periods=480)
    closes=100*np.exp(np.cumsum(rng.normal(0,.013,len(dates))))
    self.frame=pd.DataFrame({'Close':closes,'Adj Close':closes,'Dividends':0.,'Stock Splits':0.},index=dates)
    with closing(core.connect()) as c,c:
      for s in ('SBIN.NS','TCS.NS','HDFCBANK.NS','ICICIBANK.NS','INFY.NS','RELIANCE.NS','ITC.NS'):
       c.execute('INSERT INTO market_universe VALUES(?,?,?,NULL)',(s,{'SBIN.NS':'State Bank of India','ITC.NS':'ITC Ltd'}.get(s,s),'NSE'))
      c.execute("INSERT INTO prices VALUES('TCS.NS','2026-12-18',100,1000,?)",(a.stamp(T0),))
      c.execute("INSERT INTO news VALUES(?,?,?,?,?,?)",('https://example.test','State Bank of India profit rises','Fri, 18 Dec 2026 09:00:00 GMT',a.stamp(T0-dt.timedelta(minutes=5)),None,None))
      c.execute("INSERT INTO news VALUES(?,?,?,?,?,?)",('https://future.test','State Bank of India profit falls','Fri, 18 Dec 2026 13:00:00 GMT',a.stamp(T0+dt.timedelta(hours=3)),None,None))
      c.execute("INSERT INTO jobs(name,finished,status) VALUES('collect_news',?,'success')",(a.stamp(T0-dt.timedelta(minutes=5)),))
 def tearDown(self):
    self.time_patch.stop();core.DB=self.old;self.tmp.cleanup()
 def history(self,symbol,**kwargs):
    return self.frame.copy()
 def test_rotation_and_immutable_news(self):
    self.assertIn('3 new',a.record_adaptive(self.history,lambda:T0,3))
    self.assertIn('4 new',a.record_adaptive(self.history,lambda:T0,10))
    self.assertIn('0 new',a.record_adaptive(self.history,lambda:T0,10))
    d=a.overview()
    self.assertEqual(d['total'],7)
    self.assertEqual(d['unique'],7)
    self.assertEqual(d['verified'],0)
    bank=next(r for r in d['rows'] if r['symbol']=='SBIN.NS')
    self.assertEqual(bank['news_counts']['positive'],1)
    self.assertEqual(bank['news_counts']['negative'],0)
    self.assertEqual(ledger()['total'],0)
    with closing(core.connect()) as c:
     with self.assertRaises(Exception):c.execute("UPDATE adaptive_forecasts SET direction='up'")
 def test_verify_and_exclude(self):
    a.record_adaptive(self.history,lambda:T0,10)
    self.assertIn('0 newly verified',a.verify_adaptive(self.history,lambda:T0,10))
    new=pd.DataFrame({'Close':[float(self.frame.Close.iloc[-1])*1.02],
      'Adj Close':[float(self.frame.Close.iloc[-1])*1.02],'Dividends':[0.],'Stock Splits':[0.]},
      index=pd.to_datetime(['2026-12-21']))
    def provider(symbol,**kwargs):
      d=pd.concat([self.frame.tail(2),new])
      if symbol=='ITC.NS':d.loc[d.index[-1],'Dividends']=1.
      return d
    self.assertIn('6 newly verified; 1 excluded',a.verify_adaptive(provider,lambda:T1,10))
    self.assertIn('0 newly verified',a.verify_adaptive(provider,lambda:T1,10))
    d=a.overview();self.assertEqual(d['verified'],6);self.assertEqual(d['excluded'],1)
    self.assertEqual(d['pending'],0)
    self.assertEqual(d['learning']['training_rows'],6)
 def test_no_stale_or_premarket_record(self):
    self.assertIn('Waiting',a.record_adaptive(self.history,lambda:T0-dt.timedelta(hours=5),10))
    self.assertIn('0 new',a.record_adaptive(lambda s,**kw:self.frame.iloc[:-1],lambda:T0,10))
    self.assertEqual(a.overview()['total'],0)
 def test_learning_gate_and_asof(self):
    # Synthetic outcomes: challenger consistently better than price model on prior shadow forecasts.
    with closing(core.connect()) as c,c:
     for j in range(12):
      day=(dt.date(2026,11,1)+dt.timedelta(days=j)).isoformat()
      created=day+'T11:00:00+00:00';verified=day+'T23:00:00+00:00'
      for i in range(10):
       actual=a.CLASSES[i%3]; x=[float(i%3)]*len(a.FEATURES)
       base={k:1/3 for k in a.CLASSES};shadow={k:.8 if k==actual else .1 for k in a.CLASSES}
       sym=f'X{i}.NS'
       c.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
          (sym,day,created,100.,a.winner(base),json.dumps(x),json.dumps(base),json.dumps(shadow),json.dumps(base),'price-v1',60,json.dumps({'matched':0,'counts':{},'feed_available':False})))
       c.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?,?,?,?,?)',(sym,day,verified,day,101.,actual,int(actual==a.winner(base)),None))
    m,r=a.training_state(T0,fit=True)
    self.assertTrue(r['ready']);self.assertTrue(r['active']);self.assertEqual(r['training_rows'],120)
    self.assertAlmostEqual(sum(a.probability(m,[0]*len(a.FEATURES)).values()),1)
    self.assertEqual(a.training_state(dt.datetime(2026,11,1,12,tzinfo=UTC))[1]['training_rows'],0)
    self.assertIn('7 new',a.record_adaptive(self.history,lambda:T0,10))
    with closing(core.connect()) as c:
     self.assertEqual(c.execute("SELECT count(*) FROM adaptive_forecasts WHERE anchor='2026-12-18' AND model='adaptive-v1'").fetchone()[0],7)

if __name__=='__main__':unittest.main()
