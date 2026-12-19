import unittest,os,json
from unittest.mock import patch
from contextlib import closing
import pandas as pd
from test_adaptive import T0,T1
import core,audit34,v3,adaptive_learning as a
import test_adaptive

class Test34(unittest.TestCase):
    setUp=test_adaptive.PipelineTests.setUp
    tearDown=test_adaptive.PipelineTests.tearDown
    history=test_adaptive.PipelineTests.history

    def test_check(self):
        self.assertEqual(audit34.historical(self.frame)['n'],60)
        self.assertIsNone(audit34.historical(self.frame.head(200)))
        self.frame['Volume']=10
        self.frame.loc[self.frame.index[-1],'Volume']=40
        self.assertEqual(audit34.diagnostics(self.frame)['volumeRatio'],4)

    def test_calendar(self):
        v3.init()
        a.record_adaptive(self.history,lambda:T0,1)
        nxt=pd.DataFrame({'Dividends':[0.],'Stock Splits':[0.],'Open':[100.],'Close':[101.]},index=[pd.Timestamp('2026-12-21')])
        hist=lambda *args,**kw:pd.concat([self.frame,nxt])
        self.assertIn('0 newly',a.verify_adaptive(hist,lambda:T1,calendar=[]))
        at=lambda:T1+pd.Timedelta(hours=1)
        self.assertIn('1 newly',a.verify_adaptive(hist,at,calendar=['2026-12-18','2026-12-21']))
        with closing(core.connect()) as c:
            self.assertEqual(c.execute('SELECT entry FROM fp_open34').fetchone()[0],100.)
            self.assertEqual(audit34.summary(c)['sessions'],1)

    def test_signals(self):
        v3.init()
        with closing(core.connect()) as c,c:
            self.assertIsNone(audit34.summary(c)['signalAccuracy'])
            c.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',('X','a','t',100,'up','[]','{}',None,json.dumps({'up':.65,'side':.2,'down':.15}),'m',0,'{}'))
            c.execute("INSERT INTO adaptive_outcomes VALUES('X','a','v','b',99,'down',0,NULL)")
            c.execute("INSERT INTO fp_open34 VALUES('X','a',100)")
            r=audit34.summary(c)
            self.assertAlmostEqual(r['gross'],-.01)
            self.assertEqual(r['signalAccuracy'],0)
            self.assertEqual(r['mistakes'],{'up → down':1})

    @patch.dict(os.environ,{'DAILY_PRIORITY':'ZZZ'})
    def test_priority(self):
        v3.init()
        with closing(core.connect()) as c,c:
            c.executemany("INSERT INTO market_universe VALUES(?,?,'NSE',NULL)",[(f'A{i}.NS','A') for i in range(500)]+[('ZZZ.NS','Z')])
        rows=v3.select('2026-12-18')
        self.assertEqual(rows[0]['symbol'],'ZZZ.NS')
        self.assertEqual(len(rows),120)

    @patch('v3.articles',return_value=([('https://example.org','SBI profit rises',T0.isoformat(),T0.isoformat())],True))
    def test_fallback(self,m):
        r=audit34.rss_cache([dict(symbol='SBIN.NS',name='State Bank of India')],T1-pd.Timedelta(days=3))
        self.assertEqual(r['news'][0]['symbols'],['SBIN'])
