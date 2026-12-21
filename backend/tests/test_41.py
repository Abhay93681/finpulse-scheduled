import io,json,zipfile,datetime as dt,unittest
from unittest.mock import patch
from contextlib import closing
import test_adaptive as old
import core,model41 as m,bulk38,news36
P=dict(up=.9,side=.05,down=.05)

class NewTests(unittest.TestCase):
    setUp=old.PipelineTests.setUp
    tearDown=old.PipelineTests.tearDown
    def test_archive(self):
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as z:
            z.writestr('daily.csv','TradDt,SctySrs,TckrSymb,OpnPric,ClsPric,PrvsClsgPric,TtlTradgVol\n2026-12-18,EQ,SBIN,111,115,110,2300')
        self.assertEqual(bulk38.udiff(raw.getvalue(),'2026-12-18',1)[0][0],'SBIN.NS')
        with self.assertRaises(ValueError):bulk38.udiff(raw.getvalue(),'2026-12-21',1)
    def test_no_rate_limit_retry(self):
        import requests
        with patch('requests.get') as get:
            response=requests.Response();response.status_code=429
            get.return_value=response
            with self.assertRaises(requests.HTTPError):bulk38.download('2026-12-18')
            get.assert_called_once()
    def test_event(self):
        self.assertEqual(news36.event('ABC secures FDA approval')[1],1)
        self.assertEqual(news36.event('ABC net profit tumbles')[1],-1)
        self.assertEqual(news36.event('ABC may secure FDA approval')[1],0)
        self.assertEqual(news36.event('ABC profit jumps but misses estimates')[1],0)
    def test_learning(self):
        g={i:[(i,P,m.K[j%3]) for j in range(21)] for i in range(3)}
        self.assertIsNone(m.train({1:g[1]*4}))
        scale=m.train(g)
        q=m.apply(P,scale)
        self.assertLess(q['up'],P['up'])
        self.assertAlmostEqual(sum(q.values()),1)
        self.assertIsNone(m.freeze(dict(scale=scale),P,False))
        g[1]*=10
        for a,b in zip(scale,m.train(g)):self.assertAlmostEqual(a,b)
    def test_paired(self):
        with closing(core.connect()) as db,db:
            for j in range(15):
                day=dt.date(2026,11,1)+dt.timedelta(days=j)
                target=day+dt.timedelta(days=1)
                for i in range(21):
                    sym=f'S{i}.NS'
                    record={'cal41':{'control':P,'trial':{'up':.4,'side':.3,'down':.3}}}
                    db.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(sym,str(day),str(day)+'T12:00:00+00:00',100,'up','[]',json.dumps(P),None,json.dumps(P),'test',0,json.dumps(record)))
                    db.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?,?,?,?,?)',(sym,str(day),str(target)+'T12:00:00+00:00',str(target),100,m.K[i%3],int(i%3==2),None))
            before=m.report(db,dt.datetime(2026,11,3,11,tzinfo=dt.timezone.utc),True)
            self.assertEqual(before['n'],21)
            self.assertIsNone(before['scale'])
            self.assertFalse(before['qualified'])
            self.assertTrue(m.report(db,old.T1,True)['qualified'])
    def test_fallback(self):
        import requests
        with patch('requests.get') as get,patch.object(bulk38,'udiff',return_value=['data']):
            bad=requests.Response();bad.status_code=404
            good=requests.Response();good.status_code=200;good._content=b'zip'
            get.side_effect=[bad,good]
            self.assertEqual(bulk38.download('2026-12-18'),['data'])
            self.assertIn('20261218',get.call_args.args[0])
