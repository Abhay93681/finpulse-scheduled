import unittest,os,json
from unittest.mock import patch,Mock
from contextlib import closing
import test_adaptive as old
import pandas as pd
import core,v3,adaptive_learning as a,feedback43 as fb,feeds43,schedule43,pulse37,bulk38,requests
class Feedback(unittest.TestCase):
 setUp=old.PipelineTests.setUp
 tearDown=old.PipelineTests.tearDown
 history=old.PipelineTests.history
 def test_no_lookahead_or_duplicate(self):
    v3.init()
    a.record_adaptive(self.history,lambda:old.T0,7)
    self.frame.loc[pd.Timestamp('2026-12-21')]=self.frame.iloc[-1]*1.02
    a.verify_adaptive(self.history,lambda:old.T1,calendar=['2026-12-18','2026-12-21'])
    with closing(core.connect()) as c:
        self.assertEqual(fb.state(c,old.T0)[1]['learned'],0)
        m,r=fb.state(c,old.T1)
        self.assertEqual((r['learned'],r['dates'],r['paired']),(7,1,0))
        self.assertEqual(fb.state(c,old.T1),(m,r))
    a.record_adaptive(self.history,lambda:old.T1,7)
    with closing(core.connect()) as c:
        self.assertEqual(c.execute("SELECT count(json_extract(news,'$.online43')) FROM adaptive_forecasts").fetchone()[0],7)
    later=old.T1+old.dt.timedelta(days=1)
    self.frame.loc[pd.Timestamp('2026-12-22')]=self.frame.iloc[-1]*.97
    a.verify_adaptive(self.history,lambda:later,calendar=['2026-12-18','2026-12-21','2026-12-22'])
    with closing(core.connect()) as c:
        _,r=fb.state(c,later)
        self.assertEqual(r['paired'],7)
        self.assertFalse(r['better'])
 def test_open_entry(self):
    v3.init()
    p=json.dumps(dict(up=.7,side=.2,down=.1))
    sym,day='BEL.NS','2026-12-18'
    with closing(core.connect()) as c:
        c.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(sym,day,a.stamp(old.T0),100,'up','[]',p,None,p,'test',0,'{}'))
        c.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?,?,?,?,?)',(sym,day,a.stamp(old.T1),'2026-12-21',104,'up',1,None))
        self.assertEqual(fb.paper(c,old.T1)['missing'],1)
        c.execute('INSERT INTO fp_open34 VALUES(?,?,?)',(sym,day,102))
        self.assertAlmostEqual(fb.paper(c,old.T1)['mean'],104/102-1)
class Network(unittest.TestCase):
 def test_backoff(self):
    fetch=Mock(return_value=('Yahoo','HTTP 429',[]))
    args=(fetch,lambda:[('Yahoo','',{})],pulse37.valid)
    r=feeds43.merge({},old.T1,*args)
    self.assertIn('Cooling',feeds43.merge(r,old.T1,*args)['status']['Yahoo'])
    fetch.assert_called_once()
 def test_timeout(self):
    with patch('requests.get',side_effect=[requests.Timeout(),123]),patch('time.sleep'):
        self.assertEqual(bulk38.request_report('example',5),123)
 def check(self,event='schedule',success=True):
    r=dict(id=123,event=event,run_attempt=1,head_branch='main',conclusion='success',created_at='a',updated_at='b')
    j=dict(name='learn',conclusion='success',steps=[dict(name='Run python backend/cloud.py',conclusion='success' if success else 'skipped')])
    with patch.dict(os.environ,FP_ACTIONS_READ='test',GITHUB_REPOSITORY='Abhay93681/finpulse-scheduled'),patch('requests.get',side_effect=[Mock(json=Mock(return_value={'workflow_runs':[r]})),Mock(json=Mock(return_value={'jobs':[j]}))]):
        return schedule43.status()
 def test_manual(self):self.assertNotIn('confirmed',self.check('workflow_dispatch'))
 def test_skip(self):self.assertNotIn('confirmed',self.check(success=False))
 def test_schedule(self):self.assertEqual(self.check()['confirmed'],123)
