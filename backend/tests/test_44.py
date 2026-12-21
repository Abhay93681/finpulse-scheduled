import unittest,datetime as dt,json
from contextlib import closing
import test_adaptive as old
import core,v3,forward44 as f,adaptive_learning as a
from news33 import relevant
class Trials(unittest.TestCase):
 setUp=old.PipelineTests.setUp
 tearDown=old.PipelineTests.tearDown
 history=old.PipelineTests.history
 def test_ticker(self):
    for t in ('Tecsys Inc. (TSX:TCS) cash offer','Trading Strategy Report (TCS:CA)','TCS.TO stock wins','NYSE: TCS earnings','TCS Container Store profit'):
        self.assertFalse(relevant('TCS.NS',t))
    self.assertTrue(relevant('TCS.NS','Tata Consultancy Services TCS wins contract in India'))
 def test_forward(self):
    v3.init()
    a.record_adaptive(self.history,lambda:old.T0,7)
    with closing(core.connect()) as c:
        frozen=c.execute("SELECT news FROM adaptive_forecasts").fetchone()[0]
        q=json.loads(frozen)['forward44']['trial']
        self.assertAlmostEqual(sum(q.values()),1)
    self.frame.loc[old.pd.Timestamp('2026-12-21')]=self.frame.iloc[-1]*1.01
    a.verify_adaptive(self.history,lambda:old.T1,calendar=['2026-12-18','2026-12-21'])
    with closing(core.connect()) as c:
        self.assertEqual(f.report(c,old.T0)['n'],0)
        r=f.report(c,old.T1)
        self.assertEqual(r['n'],7)
        self.assertFalse(r['passes'])
        self.assertEqual(r,f.report(c,old.T1))
        self.assertEqual(c.execute("SELECT news FROM adaptive_forecasts").fetchone()[0],frozen)
 def test_risk(self):
    v3.init()
    p=dict(up=.7,side=.1,down=.2)
    obj=json.dumps(dict(forward44=dict(inputs=dict.fromkeys(f.NAMES,p),trial=p)))
    with closing(core.connect()) as c:
        for i,close in enumerate([105,90]):
            t=old.T1+dt.timedelta(days=i)
            day=t.date().isoformat()
            end=t+dt.timedelta(days=1)
            c.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',('BEL.NS',day,a.stamp(t),100,'up','[]',json.dumps(p),None,json.dumps(p),'test',0,obj))
            c.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?,?,?,?,?)',('BEL.NS',day,a.stamp(end),end.date().isoformat(),close,'up' if not i else 'down',1-i,None))
            c.execute('INSERT INTO fp_open34 VALUES(?,?,?)',('BEL.NS',day,100))
        r=f.report(c,end)
        self.assertAlmostEqual(r['drawdown'],-.102)
        self.assertAlmostEqual(r['net'],1.048*.898-1)
        self.assertEqual((r['hits'],r['signals']),(1,2))
 def test_weights(self):
    weights=f.weights({n:[.2 if n=='frequency' else 2.] for n in f.NAMES})
    self.assertGreater(weights['frequency'],weights['published'])
    self.assertAlmostEqual(sum(weights.values()),1)
    self.assertIsNone(f.strong(dict(up=.5,down=.4,side=.1)))
