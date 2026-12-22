import datetime as dt
import unittest,json
from contextlib import closing
import pandas as pd
import test_adaptive as old
import lab45 as l,core,v3,adaptive_learning as a,news36
from news_intelligence import classify
class Forward(unittest.TestCase):
 setUp=old.PipelineTests.setUp
 tearDown=old.PipelineTests.tearDown
 history=old.PipelineTests.history
 def test_freeze_and_future(self):
    v3.init()
    a.record_adaptive(self.history,lambda:old.T0,7)
    self.frame.loc[pd.Timestamp('2026-12-21')]=self.frame.iloc[-1]*1.01
    a.verify_adaptive(self.history,lambda:old.T1,calendar=['2026-12-18','2026-12-21'])
    with closing(core.connect()) as c:
        self.assertFalse(l.load(c,old.T0))
        r=l.report(l.load(c,old.T1))
        self.assertEqual((r['dates'],r['learned'],r['paired']),(1,7,0))
 def test_fit(self):
    data={i:[({'x':[float(j%3)]*20},l.K[j%3],{}) for j in range(60)] for i in range(5)}
    self.assertIsNone(l.train({0:data[0]}))
    m=l.train(data)
    p=dict(up=.3,down=.3,side=.4)
    o=l.freeze([0]*13,self.frame,(None,None),{},m,p)
    self.assertAlmostEqual(sum(o['trial'].values()),1)
    r=l.report({1:[(o,'down',p)]})
    self.assertEqual(r['paired'],1)
    self.assertEqual(len(r['scores']),4)
 def test_news(self):
    t='Bharat Electronics revenue grows 26% and Geojit cuts EPS estimates'
    self.assertEqual(classify(t),'uncertain')
    self.assertEqual(news36.event(t)[1],0)
    self.assertEqual(classify('BEL signs Varuna Lite Navy contract'),'positive')
    self.assertEqual(classify('BEL might sign a contract'),'uncertain')
 def test_balanced(self):
    s={'by_direction':{k:{'recall':i/2} for i,k in enumerate(l.K)}}
    self.assertEqual(l.dashboard(s)['balanced'],.5)
    self.assertIsNone(l.dashboard({})['balanced'])
 def test_ten(self):
    t=dt.datetime(2026,12,21,9,48,tzinfo=l.IST)
    day=str(t.date())
    r=dict(symbol='BEL',day=day,asof=t.replace(minute=45).isoformat(),created=t.isoformat(),signal='up',call='up')
    rows=[r,r.copy()]
    l.candidate(rows,t)
    self.assertNotIn('paper45',rows[1])
    at=t.replace(hour=10,minute=0)
    g={day:pd.DataFrame(dict(Open=[100.],Volume=[15]),index=[at])}
    l.mark_entry(rows,'BEL',g,at)
    self.assertNotIn('entry45',r)
    l.mark_entry(rows,'BEL',g,at+dt.timedelta(minutes=5))
    r.update(actual='up',end_price=101)
    self.assertAlmostEqual(l.portfolio(rows)['net'],.008)
    late=dict(rows[1],created=at.isoformat())
    l.candidate([late],at)
    self.assertNotIn('paper45',late)
