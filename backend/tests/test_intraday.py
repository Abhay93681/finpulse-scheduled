import unittest
from unittest.mock import patch
import pandas as pd
import numpy as np
import intraday as m

class Session(unittest.TestCase):
    def setUp(self):
        self.t=pd.Timestamp('2026-12-21 09:52',tz=m.IST)
        self.df=pd.concat([pd.DataFrame(dict(Open=100.,Close=np.linspace(100,102,75),Volume=500),
            index=pd.date_range(d,periods=75,freq='5min')) for d in pd.bdate_range(end=self.t.normalize(),periods=21)+pd.Timedelta(minutes=555)])
        self.g=m.bars(self.df,self.t)

    def test_no_future(self):
        f=m.forecast(self.g,self.t)
        self.assertEqual(f['call'],'up')
        self.assertEqual(f['samples'],20)
        self.assertEqual(len(self.g[f['day']]),7)
        self.assertAlmostEqual(sum(f['probs'].values()),1)
        self.df.loc[self.df.index>=self.t.floor('5min'),'Close']=1
        self.assertEqual(f,m.forecast(m.bars(self.df,self.t),self.t))

    def test_stale_and_gaps(self):
        self.assertIsNone(m.forecast(self.g,self.t+pd.Timedelta(minutes=16)))
        self.assertIsNone(m.forecast(self.g,self.t-pd.Timedelta(days=2)))
        self.assertIsNone(m.forecast(self.g,self.t+pd.Timedelta(days=1)))
        self.assertIsNone(m.forecast(dict(list(self.g.items())[-10:]),self.t))
        self.g['2026-12-21']=self.g['2026-12-21'].iloc[1:]
        self.assertIsNone(m.forecast(self.g,self.t))

    def test_verify(self):
        records=[dict(symbol='SBIN',**m.forecast(self.g,self.t))]
        late=self.t.replace(hour=16)
        full=m.bars(self.df,late)
        m.settle(records,'SBIN',full,self.t)
        self.assertNotIn('actual',records[0])
        m.settle(records,'SBIN',full,late)
        self.assertEqual(records[0]['actual'],'up')
        m.settle(records,'SBIN',full,late+pd.Timedelta(hours=1))
        self.assertEqual(records[0]['verified'],late.isoformat())

    def test_repeated_job(self):
        state={}
        with patch.object(m,'clock',return_value=self.t),patch.object(m,'NAMES',{'SBIN':'State Bank of India'}),patch.object(m,'GLOBAL',{}),patch.object(m,'scan',return_value=('SBIN',[],False,self.g)):
            for _ in range(2):m.update(state,self.t)
        self.assertEqual(len(state['records']),1)
        self.assertEqual(state['view']['verified'],0)
        self.assertNotIn('records',state['view'])

    def test_news(self):
        with patch('v3.articles',return_value=([('https://example.org','State Bank of India profit rises',date,'') for date in ['Sun, 20 Dec 2026 04:00:00 GMT','Mon, 21 Dec 2026 07:30:00 GMT','Thu, 17 Dec 2026 04:00:00 GMT']],True)):
            rows,ok=m.evidence('SBIN',self.t)
            self.assertTrue(ok)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['tone'],'positive')
