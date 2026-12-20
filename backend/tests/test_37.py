import datetime as dt
import unittest
import test_adaptive as base
import adaptive_learning as a, v3, pulse37 as p, core
from contextlib import closing
from unittest.mock import patch
from test_adaptive import T0,T1

class Pulse(unittest.TestCase):
    setUp=base.PipelineTests.setUp
    tearDown=base.PipelineTests.tearDown
    history=base.PipelineTests.history

    def test_filter(self):
        x=dict(title='TCS secures new order',published=T0.isoformat(),url='https://example.org/t',source='Google News RSS')
        rows=p.valid([x,x,dict(x,title='bad',url='javascript:bad'),dict(x,title='early',published=T1.isoformat()),dict(x,title='old',published=(T0-dt.timedelta(days=3)).isoformat())],T0)
        self.assertEqual(len(rows),1)
        with closing(core.connect()) as c,c:
            packet=dict(at=T0.isoformat(),news=rows+[dict(x,url='https://example.org/2',source='GDELT')])
            self.assertEqual(p.ingest(c,packet),1)
            self.assertEqual(p.ingest(c,packet),0)
        self.assertEqual(a.company_news('TCS.NS','TCS',a.news_index(T0))['matched'],1)
        self.assertEqual(a.company_news('TCS.NS','TCS',a.news_index(T0-dt.timedelta(minutes=1)))['matched'],0)

    def test_rate_limit(self):
        from unittest.mock import MagicMock
        get=MagicMock()
        with patch.dict('sys.modules',{'requests':MagicMock(get=get)}):
            get.return_value.ok=False
            get.return_value.status_code=429
            self.assertEqual(p.fetch(next(p.sources()))[1],'HTTP 429')

    def test_retry(self):
        v3.init()
        day=T1.date().isoformat()
        with closing(core.connect()) as c,c:
            c.execute('INSERT INTO fp_rotation VALUES(?,?)',('SBIN.NS',day))
        a.attempt('record','SBIN.NS',day,'unavailable','No data',T1-dt.timedelta(hours=1))
        with patch.object(v3,'indices',return_value='test'),patch.object(v3,'gather',return_value=(set(),'test')),patch.object(a,'source_history',self.history),patch.object(a,'record_adaptive') as record,patch.object(v3.time,'sleep'):
            v3.run(day)
            self.assertEqual(record.call_args.kwargs['selection'][0]['symbol'],'SBIN.NS')
