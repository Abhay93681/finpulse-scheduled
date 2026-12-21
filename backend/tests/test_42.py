import datetime as dt,os,unittest
from unittest.mock import patch,Mock
from contextlib import closing
import test_adaptive as base
import bulk38,news33,news36,pulse37,core,v3,research40,adaptive_learning as a
class TestNew(unittest.TestCase):
    setUp=base.PipelineTests.setUp
    tearDown=base.PipelineTests.tearDown
    def test_bel(self):
        lookup=news33.lookup_for([dict(symbol='BEL.NS',name='Bharat Electronics Limited'),dict(symbol='BELRISE.NS',name='Belrise Industries')])
        for t in ['BEL wins major contract','Bharat Electronics cuts guidance','NSE: BEL results']:
            self.assertEqual(news33.tags(lookup,t),['BEL'])
        for t in ['BEL Fuse wins order','BELRISE wins order','BEL Canada stock','BELLACASA shares rise']:
            self.assertNotIn('BEL',news33.tags(lookup,t))
        self.assertEqual(news36.event('BEL wins major contract')[1],1)
        self.assertEqual(news36.event('BEL cuts guidance')[1],-1)
    def test_feeds(self):
        with patch.dict(os.environ,GITHUB_ACTIONS='true',FP_NEWS_SLOT='37 2 * * 1-5'):
            tags=[s[0] for s in pulse37.sources()]
            self.assertIn('BEL',tags)
            self.assertNotIn('Yahoo',tags)
    def test_rate(self):
        with patch('requests.get',return_value=Mock(status_code=429)) as get:
            self.assertIn('429',pulse37.fetch(('Yahoo','https://example.org',{}))[1])
            self.assertEqual(get.call_count,1)
    def test_timeout(self):
        import requests
        response=Mock(ok=True,status_code=200)
        response.json.return_value={'articles':[]}
        with patch('requests.get',side_effect=[requests.Timeout(),response]) as get,patch('time.sleep'):
            self.assertEqual(pulse37.fetch(('GDELT','https://example.org',{}))[1],'0 recent')
            self.assertEqual(get.call_args.kwargs['params']['maxrecords'],12)
    def test_archive(self):
        import requests
        err=requests.HTTPError(response=Mock(status_code=403))
        with patch.object(bulk38,'download',side_effect=err) as download:
            r=bulk38.Reader(['2026-12-17','2026-12-18'],'2026-12-18',float('inf'),15)
            self.assertIn('403',r.status)
            self.assertEqual(download.call_count,1)
    def test_pending_and_origin(self):
        v3.init()
        a.record_adaptive(lambda *args,**kwargs:self.frame.copy(),lambda:base.T0,7)
        with closing(core.connect()) as db,db:
            self.assertEqual(research40.review(db,base.T1)['pending'],1)
            db.execute("INSERT INTO jobs(name,detail,status) VALUES('scheduled_run','Trigger: Scheduled|456','success')")
            snap=v3.snapshot(db,a.overview())
            self.assertEqual((snap['trigger'],snap['runId']),('Scheduled','456'))
