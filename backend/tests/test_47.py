import datetime as dt
import sqlite3,unittest
from unittest.mock import patch
import numpy as np,pandas as pd
import intelligence47 as m,ten47
from intraday45 import K
from zoneinfo import ZoneInfo
class Historical(unittest.TestCase):
    def setUp(self):
        days=pd.bdate_range('2025-01-01',periods=220)
        self.calendar=[str(d.date()) for d in days]
        rng=np.random.default_rng(47)
        self.frame=pd.DataFrame(dict(session=self.calendar,Close=100*np.cumprod(1+rng.normal(0,.012,len(days))),Volume=500_000,Dividends=0))
    def test_no_future_label_and_gap(self):
        rows,x,risk=m.features(self.frame,self.calendar)
        self.assertTrue(rows);self.assertEqual(len(x),13);self.assertFalse(risk)
        self.assertTrue(all(a<b<=self.calendar[-1] for a,b,*_ in rows))
        changed=self.frame.copy();changed.loc[200,'Dividends']=1
        rows2,x2,risk2=m.features(changed,self.calendar)
        self.assertIsNone(x2);self.assertTrue(risk2)
        self.assertFalse(any(b==self.calendar[200] for _,b,*_ in rows2))
        gap=self.frame.drop(index=210).reset_index(drop=True)
        self.assertIsNone(m.features(gap,self.calendar)[1])
    def test_cache_and_asof(self):
        rows,_,_=m.features(self.frame,self.calendar)
        with sqlite3.connect(':memory:') as db:
            m.init(db);m.save(db,'BEL',self.calendar[-1],'2026-12-22T12:00:00+00:00',rows)
            self.assertEqual(len(m.load(db,self.calendar[-1],'2026-12-22T13:00:00+00:00')[0]),len(rows))
            self.assertFalse(m.load(db,self.calendar[-1],'2026-12-22T11:00:00+00:00')[0])
    def test_chronological_model(self):
        rows=[]
        for i in range(110):
            for j in range(30):
                k=j%3
                rows.append((self.calendar[i],self.calendar[i+1],[float(k)]*13,K[k]))
        model,report=m.train(rows)
        self.assertTrue(report['ready']);self.assertIsNotNone(model);self.assertEqual(len(report['models']),3)
        self.assertLess(report['windows']['selection'][1],report['windows']['confirmation'][0])
        self.assertGreater(report['holdout']['candidate']['accuracy'],.95)
        p=dict(down=.3,side=.4,up=.3)
        review,q=m.freeze(p,model,[2.]*13,[],{}, {'price':{'eligible':False}},True)
        self.assertEqual(q,p);self.assertTrue(m.valid(review['trial']))
    def test_news_only_with_eligible_event(self):
        p=dict(down=.3,side=.4,up=.3)
        r,q=m.freeze(p,None,None,[],{'reason':'eligible','strength':.8},{},True)
        self.assertEqual(q,p);self.assertGreater(r['newsTrial']['up'],p['up'])
        r,q=m.freeze(p,None,None,['Low liquidity'],{'reason':'eligible','strength':.8},{},True)
        self.assertIsNone(r['newsTrial'])
        self.assertIsNone(m.train([])[0])

class Ten(unittest.TestCase):
    def test_exact_target(self):
        day='2026-12-21';t=ten47.target(day);p=dict(down=.1,side=.1,up=.8)
        row=dict(symbol='BEL',day=day,created=(t-dt.timedelta(minutes=5)).isoformat(),ten47=dict(base=p,trial=p))
        g=pd.DataFrame(dict(Open=[100.,101.],Close=[100.,101.],Volume=[100,100]),index=[t,t.replace(hour=15,minute=25)])
        ten47.settle([row],'BEL',{day:g},t.replace(hour=15,minute=59))
        self.assertNotIn('actual',row['ten47'])
        ten47.settle([row],'BEL',{day:g},t.replace(hour=16))
        self.assertEqual(row['ten47']['actual'],'up')
        self.assertEqual(ten47.report([row,row],t.replace(hour=17))['n'],1)
        late=dict(row,created=t.isoformat())
        self.assertEqual(ten47.report([late],t.replace(hour=17))['recorded'],0)
