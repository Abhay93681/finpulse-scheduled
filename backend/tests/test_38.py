import unittest,os
from contextlib import closing
from unittest.mock import patch
import test_adaptive as base
import core,bulk38,news33,adaptive_learning as a, v3,coverage35
from test_adaptive import T0,T1
import pandas as pd

class Check38(unittest.TestCase):
    setUp=base.PipelineTests.setUp
    tearDown=base.PipelineTests.tearDown
    def test_identity(self):
        for s,t in [('TRENT','NBA punishes Bucks, Trent for salary cap evasion scheme'),('TRENT','Gary Trent Jr. responds to NBA ruling'),('TCS','TCS tax collected at source rates'),('SBIN','SBI Cards profit rises'),('OIL','Oil prices surge'),('SIEMENS','Siemens AG CDR Stock Price Prediction')]:
            self.assertFalse(news33.relevant(s,t))
        for s,t in [('TRENT','Trent Ltd profit rises'),('TCS','TCS wins major contract'),('OIL','Oil India raises guidance')]:
            self.assertTrue(news33.relevant(s,t))
    def test_records(self):
        raw='SYMBOL, SERIES, DATE1, OPEN_PRICE, CLOSE_PRICE, PREV_CLOSE, TTL_TRD_QNTY\nABC, EQ, 18-Dec-2026, 102, 103, 100, 800'
        self.assertEqual(bulk38.parse(raw,'2026-12-18',1)[0][0],'ABC.NS')
        with self.assertRaises(ValueError):bulk38.parse(raw,'2026-12-21',1)
        rows=[('2026-12-18',102,103,100,800),('2026-12-21',105,106,51,500)]
        dates=[x[0] for x in rows]
        self.assertEqual(len(bulk38.frame(rows,dates,dates[-1])),1)
        self.assertIsNone(bulk38.frame(rows,dates,'2026-12-22'))
    @patch.dict(os.environ,FP_BROAD='1')
    def test_scale(self):
        v3.init()
        with closing(core.connect()) as c,c:
            c.executemany("INSERT INTO market_universe VALUES(?,?,'NSE',NULL)",[(f'X{i}.NS','Test') for i in range(2641)])
        self.assertEqual(len(v3.select('2026-12-18')),2648)
        self.assertEqual(coverage35.capacity(),2648)
    @patch.dict(os.environ,FP_BROAD='1')
    def test_bulk_verify(self):
        current=[T0]
        v3.init()
        f=self.frame.copy()
        f['Volume']=1000
        f['Open']=f.Close
        f.loc[pd.Timestamp('2026-12-21')]=f.iloc[-1].copy()
        f.loc[pd.Timestamp('2026-12-21'),'Close']*=1.02
        def source(s,**kw):
            if s not in ('^NSEI','SBIN.NS','TCS.NS'):raise AssertionError('unexpected individual quote')
            return f.loc[:str(current[0].date())]
        def cache(dates,day,deadline):
            d=source('^NSEI')
            rows=[(str(i.date()),r.Open,r.Close,prev,r.Volume) for (i,r),prev in zip(d.iterrows(),d.Close.shift().fillna(100))]
            with closing(core.connect()) as c:
                return {s:rows[-225:] for s, in c.execute('SELECT symbol FROM market_universe')},225
        rec,verify=a.record_adaptive,a.verify_adaptive
        with patch.object(v3,'indices',return_value='cached'),patch.object(v3,'gather',return_value=(set(),'rules')),patch.object(v3.time,'sleep'),patch.object(a,'source_history',source),patch.object(bulk38,'cache',cache),patch.object(a,'record_adaptive',side_effect=lambda **kw:rec(get_time=lambda:current[0],**kw)),patch.object(a,'verify_adaptive',side_effect=lambda **kw:verify(get_time=lambda:current[0],**kw)):
            for t in [T0,T1,T1]:
                current[0]=t
                v3.run(str(t.date()))
        report=a.overview()
        self.assertEqual(report['verified'],7)
        self.assertEqual(report['pending'],7)
        self.assertEqual(report['learning']['training_rows'],7)
        with closing(core.connect()) as c:
            self.assertEqual(c.execute('select count(*) from fp_long').fetchone()[0],28)
