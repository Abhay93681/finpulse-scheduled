from contextlib import closing
import json, unittest
import test_adaptive as old
from test_adaptive import T0,T1
import core, v3, research40, news36, news33, adaptive_learning as a
import pandas as pd
from test_intraday import Session as _Fixture
import intraday
setup=_Fixture.setUp
del _Fixture

class Morning(unittest.TestCase):
    setUp=setup
    def test_missing_midday(self):
        groups={k:g.drop(g.index[40]) if len(g)==75 else g for k,g in self.g.items()}
        self.assertEqual(intraday.forecast(groups,self.t)['samples'],20)
        broken={k:g.iloc[:-1] if len(g)>20 else g for k,g in groups.items()}
        self.assertIsNone(intraday.forecast(broken,self.t))
    def test_reasons(self):
        self.assertIn('Delayed',research40.missing(self.g,self.t+pd.Timedelta(minutes=18)))
        self.assertIn('unavailable',research40.missing({},self.t))
    def test_late(self):
        rec=dict(symbol='SBIN',created=self.t.replace(hour=16).isoformat(),**intraday.forecast(self.g,self.t))
        late=self.t.replace(hour=16)
        intraday.settle([rec],'SBIN',intraday.bars(self.df,late),late)
        self.assertNotIn('actual',rec)

class Daily(unittest.TestCase):
    setUp=old.PipelineTests.setUp
    tearDown=old.PipelineTests.tearDown
    history=old.PipelineTests.history
    def test_forward(self):
        v3.init()
        a.record_adaptive(self.history,lambda:T0,selection=v3.select('2026-12-18'))
        with closing(core.connect()) as db:
            info=json.loads(db.execute("select news from adaptive_forecasts where symbol='SBIN.NS'").fetchone()[0])
            e=info['event36']
            self.assertGreater(e['preview39']['up'],e['base']['up'])
            self.assertEqual(research40.review(db,T1)['n'],0)
        self.frame.loc[pd.Timestamp('2026-12-21')]=self.frame.iloc[-1]*1.02
        a.verify_adaptive(self.history,lambda:T1,calendar=['2026-12-18','2026-12-21'])
        with closing(core.connect()) as db:
            self.assertEqual(research40.review(db,T0)['n'],0)
            r=research40.review(db,T1)
            self.assertEqual(r['n'],1)
            self.assertLess(r['news']['loss'],r['price']['loss'])
    def test_events(self):
        for t in ('SBI receives tax demand order','TCS receives court order','SBI may win contract'):
            self.assertEqual(news36.event(t)[1],0)
        self.assertEqual(news36.event('TCS signs five year contract')[1],1)
        self.assertEqual(news36.event('RBI fines SBI')[1],-1)
        self.assertFalse(news33.relevant('TITAN','Titan Minerals profit rises'))
    def test_bounds(self):
        p=research40.blend({'down':.6,'up':.4},[0,2]*90)
        self.assertAlmostEqual(sum(p.values()),1)
        self.assertGreater(min(p.values()),0)
        self.assertLess(p['down'],.6)
        self.assertEqual(a.direction(99.5/100-1),'side')
