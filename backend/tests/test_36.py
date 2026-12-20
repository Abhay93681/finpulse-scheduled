import unittest,datetime as dt,sqlite3,json
import news36 as n
from test_news33 import NOW,item
price=dict(up=.35,down=.35,side=.3)
class EventTests(unittest.TestCase):
    def test_repeats(self):
        a=item('SBI wins contract - Times',12)
        b=item('SBI bags major order - Other',13)
        self.assertEqual(n.evidence([a,b],NOW)['strength'],.5)
        self.assertEqual(n.evidence([a,item('SBI cuts guidance')],NOW)['strength'],0)

    def test_unclear(self):
        for text in ('TCS profit rises but cuts guidance','SBI may win order','SBI wins order?','TCS share price today','SBI net profit rises despite losses'):
            self.assertEqual(n.event(text)[1],0)
        self.assertEqual(n.event('SBI credit rating downgraded')[1],-1)
        self.assertEqual(n.event('TCS receives regulatory approval')[1],1)
        self.assertEqual(n.evidence([item('SBI profit rises',-1),item('TCS wins order',49)],NOW)['strength'],0)

    def test_cache(self):
        c=sqlite3.connect(':memory:')
        c.execute('CREATE TABLE news(url PRIMARY KEY,title,published,fetched)')
        data=dict(feeds={'TCS':dict(checked=NOW.isoformat(),news=[dict(url='https://sample.test/'+str(i),title='TCS profit rises',at=(NOW-dt.timedelta(hours=i)).isoformat()) for i in (2,-1,80)])})
        self.assertEqual(n.import_cache(c,data,NOW),1)
        self.assertEqual(n.import_cache(c,data,NOW),0)
        c.close()

    def test_adjust(self):
        for x in [-.25,0,.25]:
            probs=n.adjust(price,x)
            self.assertAlmostEqual(sum(probs.values()),1)
            self.assertTrue(all(0<=p<=1 for p in probs.values()))
        self.assertGreater(n.adjust(price,.25)['up'],price['up'])
        self.assertIsNone(n.freeze([],NOW,price,dict(beta=.2))['trial'])
        self.assertIsNone(n.freeze([item('SBI profit rises')],NOW,price,dict(beta=None))['trial'])

    def test_forward_only(self):
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
        db.executescript('CREATE TABLE adaptive_forecasts(symbol,anchor,created,news,price_probs);CREATE TABLE adaptive_outcomes(symbol,anchor,verified,actual_direction);')
        for i in range(201):
            day=NOW-dt.timedelta(days=30-i%20)
            side=1 if i%2 else -1
            truth='side' if i%15==0 else 'up' if side>0 else 'down'
            info=dict(event36=dict(strength=side,trial=n.adjust(price,.2*side)))
            db.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?)',(i,str(day.date()),day.isoformat(),json.dumps(info),json.dumps(price)))
            db.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?)',(i,str(day.date()),(day+dt.timedelta(days=1) if i!=200 else NOW+dt.timedelta(hours=1)).isoformat(),truth))
        r=n.report(db,NOW)
        self.assertEqual(r['paired'],200)
        self.assertTrue(r['qualified'])
        self.assertFalse(n.report(db,NOW-dt.timedelta(days=15))['qualified'])
        db.execute("UPDATE adaptive_outcomes SET actual_direction=CASE actual_direction WHEN 'up' THEN 'down' WHEN 'down' THEN 'up' ELSE 'side' END")
        self.assertFalse(n.report(db,NOW)['qualified'])
        self.assertEqual(n.report(db,NOW)['beta'],0)
        db.close()
