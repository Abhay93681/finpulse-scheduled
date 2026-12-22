import datetime as dt
import json,os,unittest
from unittest.mock import patch,Mock
import intraday as m
import intelligence32 as s
from news_intelligence import classify

class Audit(unittest.TestCase):
    def test_relevance(self):
        self.assertFalse(s.matches('NTPC.NS','RRB NTPC recruitment 2026'))
        self.assertFalse(s.matches('SBIN','SBI Mutual Fund increases stake'))
        self.assertTrue(s.matches('NTPC','NTPC wins order'))
        self.assertTrue(s.matches('SBIN','State Bank of India profit rises'))
        self.assertEqual(classify('Net profit surges 12%'),'positive')
        self.assertEqual(classify('Profit may fall'),'uncertain')
        self.assertEqual(classify('Earnings slump, net profit drops'),'negative')

    def test_recent(self):
        now=dt.datetime(2026,12,19,tzinfo=dt.timezone.utc)
        rows=[dict(title=str(n),published=(now-dt.timedelta(hours=n)).isoformat(),url='https://example.test') for n in (75,1,1,-1,5)]
        self.assertEqual([i['title'] for i in s.recent(rows,now)],['1','5'])

    def test_funds(self):
        fake=Mock()
        fake.json.return_value={'meta':{'scheme_code':119551,'scheme_name':'Test'},'data':[{'date':'18-12-2026','nav':'110'},{'date':'18-12-2025','nav':'100'}]}
        api=Mock(return_value=fake)
        with patch.dict(os.environ,MF_SCHEMES='119551'),patch.dict('sys.modules',requests=Mock(get=api)):
            now=dt.datetime(2026,12,19)
            out=s.fund_snapshot({},now)
            self.assertAlmostEqual(out['items'][0]['returns']['1'],.10,places=3)
            api.side_effect=TimeoutError
            self.assertTrue(s.fund_snapshot(out,now)['items'][0]['cached'])

    def test_shadow_and_gate(self):
        def example(i):
            day=(dt.date(2026,11,1)+dt.timedelta(days=i%20)).isoformat()
            actual=s.LABELS[i%3]
            return dict(day=day,symbol='S'+str(i//20),created=day+'T09:45:00+05:30',asof=day+'T09:40:00+05:30',verified=day+'T16:00:00+05:30',features=[float(i%3)]*16,actual=actual,
                shadow={k:.8 if k==actual else .1 for k in s.LABELS},base=dict(up=.4,side=.3,down=.3))
        data=[example(i) for i in range(300)]
        def run(n):
            f={'probs':dict(up=.38,down=.32,side=.30),'features':[2.]*16}
            a=s.learn(data[:n],[dict(forecast=f)],'2026-12-19')
            json.dumps(f,allow_nan=False)
            return a['stage'],f['signal']
        self.assertEqual(run(149),('Collecting outcomes','none'))
        self.assertEqual(run(150),('Shadow testing','none'))
        self.assertEqual(run(300),('Context model','up'))
        for r in data:r['shadow']=r['base']
        self.assertEqual(run(300),('Shadow testing','none'))

    def test_coverage(self):
        self.assertGreaterEqual(len(m.NAMES),100)
        self.assertEqual(s.SECTOR['SBIN'],'Banks')
        self.assertEqual(s.SECTOR['HDFCBANK'],'Banks')

    def test_context(self):
        rows=[dict(sector='Banks',feed=True,news=[dict(tone='negative')],forecast=dict(probs=dict(up=.6,down=.3,side=.1),move=i,sigma=1,volume=20,asof='2026-12-21T09:50:00+05:30',day='2026-12-21')) for i in (1,2,5)]
        s.context(rows,[dict(day='2026-12-18',move=3,name='Nasdaq'),dict(day='2026-12-21',move=1,name='Nifty 50'),dict(day='2026-12-22',move=7,name='Nikkei')])
        f=rows[0]['forecast']
        self.assertEqual([f[x] for x in ['sectorMove','nifty','globalMove','balance']],[2,1,3,-1])
