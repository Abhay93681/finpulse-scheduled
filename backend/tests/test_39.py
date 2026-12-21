import datetime as dt
import unittest
import news33,news36,impact39
from test_news33 import NOW,item

P=dict(up=.40,side=.20,down=.40)
class Impact(unittest.TestCase):
    def test_direction(self):
        for headline,side in [('SBI profit rose 13%','up'),('SBI cuts guidance','down'),('SBI won major contract','up'),('SBI profit plunged 8%','down')]:
            out=impact39.make_trial(P,[item(headline)],NOW)
            self.assertGreater(out['after'][side],P[side])
            self.assertAlmostEqual(sum(out['after'].values()),1)
            self.assertLessEqual(abs(out['after'][side]-P[side]),.04)
        self.assertEqual(P,dict(up=.4,side=.2,down=.4))
    def test_unreliable(self):
        for items in [[item('SBI may win contract')],[item('SBI profit rises',-1)],[item('SBI wins order',49)],[item('SBI profit rises'),item('SBI cuts guidance')],[item('SBI profit rises but misses estimates')],[item('SBI failed to win contract')]]:
            self.assertEqual(impact39.make_trial(P,items,NOW)['after'],P)
        x=item('SBI profit rises')
        self.assertEqual(impact39.make_trial(P,[x,x],NOW),impact39.make_trial(P,[x],NOW))
    def test_sbi(self):
        lookup=news33.lookup_for([dict(symbol='SBIN.NS',name='State Bank of India'),dict(symbol='BANKINDIA.NS',name='Bank of India')])
        self.assertEqual(news33.tags(lookup,'State Bank of India profit rises'),['SBIN'])
        self.assertEqual(news33.tags(lookup,'State Bank of India and Bank of India profit rises'),['BANKINDIA','SBIN'])
        r=dict(symbol='SBIN',checked=NOW.isoformat(),feed=True,news=[dict(title='State Bank of India profit rises',url='https://example.org',at=(NOW-dt.timedelta(hours=1)).isoformat(),tone='positive')],forecast=dict(probs=P.copy(),asof=NOW.isoformat(),model='price'))
        impact39.apply(r,lookup,NOW,dict(active=False))
        self.assertEqual(r['forecast']['probs'],P)
        self.assertGreater(r['forecast']['impact39']['after']['up'],.40)
        impact39.apply(r,lookup,NOW,dict(active=True))
        self.assertGreater(r['forecast']['probs']['up'],.4)
        impact39.apply(r,lookup,NOW+dt.timedelta(hours=1),dict(active=True))
        self.assertEqual(r['forecast']['impact39']['strength'],0)
    def test_shadow(self):
        records=[]
        for i in range(220):
            t=NOW-dt.timedelta(days=1+i//10)
            label=['up','down','side'][i%3]
            news=item('SBI profit rises' if label=='up' else 'SBI cuts guidance')
            news['published']=t.isoformat()
            records.append(dict(day=str(t.date()),symbol=str(i%10),asof=t.isoformat(),actual=label,created=t.isoformat(),verified=(t+dt.timedelta(hours=2)).isoformat(),impact39=impact39.make_trial(P,[news],t)))
        self.assertTrue(impact39.compare(records,NOW)['active'])
        self.assertEqual(impact39.compare(records*2,NOW)['count'],220)
        for r in records:r['actual']='down' if r['actual']=='up' else 'up'
        self.assertFalse(impact39.compare(records,NOW)['active'])
        self.assertEqual(impact39.compare(records,NOW-dt.timedelta(days=30))['count'],0)
