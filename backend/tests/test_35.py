import datetime as dt
import os, unittest
from unittest.mock import patch
from contextlib import closing
import core,coverage35 as m,v3,test_adaptive
import adaptive_learning as a
from test_adaptive import T0,T1

class Upgrade(unittest.TestCase):
    setUp=test_adaptive.PipelineTests.setUp
    tearDown=test_adaptive.PipelineTests.tearDown
    history=test_adaptive.PipelineTests.history
    def test_amfi(self):
        raw="""Scheme Code;ISIN;ISIN;Scheme Name;Plan;Option;Net Asset Value;Date
135762;A;-;Example Fund;Direct Plan;Growth Option;31.7989;18-Dec-2026
135762;A;-;Example;31;17-Dec-2026
123456;B;-;Old format;100;18-Dec-2026
123457;B;-;Future;200;23-Dec-2026
123458;B;-;Broken;NaN;18-Dec-2026"""
        result=m.amfi(raw,T0.date())
        self.assertEqual(len(result),2)
        self.assertEqual(result[0][2],31.7989)
        self.assertIn('Direct Plan',result[0][1])

    @patch.dict(os.environ,FP_DAILY_LIMIT='300',DAILY_PRIORITY='')
    def test_batch(self):
        v3.init()
        with closing(core.connect()) as c,c:
            c.executemany("INSERT INTO market_universe VALUES(?,?,'NSE',NULL)",[(f'A{i}.NS','A') for i in range(650)])
        symbols=[r['symbol'] for r in v3.select('2026-12-18')]
        self.assertEqual(len(set(symbols)),300)
        self.assertEqual(symbols[:2],['SBIN.NS','TCS.NS'])

    def test_counts(self):
        v3.init()
        a.record_adaptive(self.history,lambda:T0,selection=v3.select('2026-12-18'))
        with closing(core.connect()) as c:
            state=a.overview()
            stocks=v3.snapshot(c,state)['stocks']
            r=m.status(c,state,stocks,c.execute('SELECT symbol FROM market_universe'))
            self.assertEqual(r['listed'],7)
            self.assertEqual(r['counts'],{1:7,5:7,20:7})
            self.assertEqual(r['reasons']['SBIN.NS'],'Recorded')
            self.assertEqual(r['performance'],{})

    @patch('v3.research',side_effect=ValueError('no longer history'))
    def test_horizon_failure_isolated(self,_):
        v3.init()
        a.record_adaptive(self.history,lambda:T0,selection=v3.select('2026-12-18')[:1])
        self.assertEqual(a.overview()['today_count'],1)

    def test_limits(self):
        for cfg,expected in [('999',500),('oops',120),('300',300)]:
            with patch.dict(os.environ,FP_DAILY_LIMIT=cfg):self.assertEqual(m.capacity(),expected)

    @patch.dict(os.environ,FP_DAILY_LIMIT='300',DAILY_PRIORITY='')
    def test_two_days(self):
        import pandas as pd
        from unittest.mock import Mock
        from publish_dashboard import export
        from pathlib import Path
        import json
        v3.init()
        def source(s,**kw):
            frame=self.frame.copy()
            frame['Volume']=10000.
            frame['Open']=frame.Close
            if s=='SBIN.NS' and not seen:
                seen.append(s)
                return frame.iloc[:-1]
            if current[0]==T1:
                frame.loc[pd.Timestamp('2026-12-21')]=frame.iloc[-1].copy()
                frame.loc[pd.Timestamp('2026-12-21'),'Close']*=1.02
            return frame
        current=[T0]
        seen=[]
        record=a.record_adaptive
        verify=a.verify_adaptive
        with patch.object(v3,'indices',return_value='cached'),patch.object(v3,'gather',return_value=(set(),'rules')),patch.object(v3.time,'sleep'),patch.object(a,'source_history',source),patch.object(a,'record_adaptive',side_effect=lambda **kw:record(get_time=lambda:current[0],**kw)),patch.object(a,'verify_adaptive',side_effect=lambda **kw:verify(get_time=lambda:current[0],**kw)):
            for day in (T0,T1):
                current[0]=day
                v3.run(day.date().isoformat())
        with closing(core.connect()) as c,c:
            c.execute("INSERT INTO jobs(name,finished,status) VALUES('scheduled_run',?,'success')",(T1.isoformat(),))
        export(Path(self.tmp.name))
        result=json.loads((Path(self.tmp.name)/'snapshot.json').read_text())
        self.assertEqual(result['adaptive']['verified'],7)
        self.assertEqual(result['research']['coverage']['counts'],{'1':7,'5':7,'20':7})
        self.assertEqual(result['research']['coverage']['reasons']['SBIN.NS'],'Recorded')
