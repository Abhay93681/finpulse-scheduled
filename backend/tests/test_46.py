import unittest
import datetime as dt
from copy import deepcopy
import autopilot46 as a
from intraday45 import K
from zoneinfo import ZoneInfo

def probs(k,p):
    return {label:p if label==k else (1-p)/2 for label in K}
def pairs(days=20):
    return [(str(dt.date(2026,1,1)+dt.timedelta(days=d)),k,probs(k,.45),probs(k,.8)) for d in range(days) for k in K for _ in range(10)]
class TestGate46(unittest.TestCase):
    def test_minimum(self):
        self.assertFalse(a.gate(pairs(19))['eligible'])
        self.assertFalse(a.gate(pairs()[:10])['eligible'])
        self.assertTrue(a.gate(pairs())['eligible'])
    def test_reversed_and_recent_regression(self):
        self.assertFalse(a.gate([(d,k,q,p) for d,k,p,q in pairs()])['eligible'])
        data=pairs(30)
        data[-150:]=[(d,k,p,probs(K[(K.index(k)+1)%3],.9)) for d,k,p,q in data[-150:]]
        r=a.gate(data)
        self.assertFalse(r['eligible'])
        self.assertTrue(r['drift'])
    def test_published_control_frozen(self):
        f=dict(probs=probs('side',.6),trial45=probs('up',.8),model='original',call='side',signal='none')
        old=deepcopy(f)
        self.assertFalse(a.apply_intraday(f,{'eligible':False}))
        self.assertEqual(f['probs'],old['probs'])
        self.assertTrue(a.apply_intraday(f,{'eligible':True}))
        self.assertEqual((f['call'],f['signal']),('up','up'))
        self.assertEqual(f['control46'],old['probs'])
    def test_daily_uses_frozen_control(self):
        data={}
        for d,k,p,q in pairs():
            data.setdefault(d,[]).append((dict(control46=p,trial=q),k,q))
        self.assertTrue(a.daily(data)['eligible'])
    def test_intraday_no_same_day_or_duplicate(self):
        now=dt.datetime(2026,12,22,17,tzinfo=ZoneInfo('Asia/Kolkata'))
        day='2026-12-21'
        row=dict(day=day,symbol='BEL',created=day+'T09:40:00+05:30',asof=day+'T09:35:00+05:30',
                 verified=day+'T16:00:00+05:30',actual='up',probs=probs('up',.8),control46=probs('up',.45),trial45=probs('up',.8))
        self.assertEqual(a.intraday([row,row.copy()],now)['n'],1)
        self.assertEqual(a.intraday([dict(row,verified='2026-12-23T16:00:00+05:30')],now)['n'],0)
    def test_invalid_probabilities(self):
        self.assertFalse(a.gate([(d,k,p,{'up':1}) for d,k,p,q in pairs()])['eligible'])

class TestRecovery(unittest.TestCase):
    def test_requires_real_completed_data(self):
        import sqlite3,recovery46
        with sqlite3.connect(':memory:') as c:
            c.executescript("""
              CREATE TABLE jobs(id INT,name TEXT,finished TEXT,status TEXT);
              CREATE TABLE market_universe(symbol TEXT);
              CREATE TABLE adaptive_forecasts(symbol TEXT,anchor TEXT);
              CREATE TABLE adaptive_outcomes(symbol TEXT,anchor TEXT);
              INSERT INTO market_universe VALUES('BEL'),('SBIN');
              INSERT INTO adaptive_forecasts VALUES('BEL','2026-12-22');
            """)
            self.assertFalse(recovery46.check(c,'2026-12-22',True)[0])
            c.execute("INSERT INTO jobs VALUES(1,'scheduled_run','2026-12-22T15:00:00+00:00','success')")
            self.assertTrue(recovery46.check(c,'2026-12-22',True)[0])
            self.assertFalse(recovery46.check(c,'2026-12-22',False)[0])
            c.execute("INSERT INTO adaptive_forecasts VALUES('SBIN','2026-12-22')")
            self.assertTrue(recovery46.check(c,'2026-12-22',False)[0])
            c.execute("INSERT INTO adaptive_forecasts VALUES('SBIN','2026-12-21')")
            self.assertFalse(recovery46.check(c,'2026-12-22',False)[0])
