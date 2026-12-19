import unittest,datetime as dt,sqlite3,json
import news33 as n
from news_intelligence import classify
NOW=dt.datetime(2026,12,19,12,tzinfo=dt.timezone.utc)
def item(title,hours=1):
    return dict(title=title,published=(NOW-dt.timedelta(hours=hours)).isoformat(),url='https://example.org/'+str(hours),label=classify(title))
class NewsTests(unittest.TestCase):
    def test_corpus(self):
        cat=[dict(symbol='SBIN.NS',name='State Bank of India'),dict(symbol='TCS.NS',name='Tata Consultancy Services'),dict(symbol='NTPC.NS',name='NTPC Limited')]
        rows=[item('SBI wins new contract - Paper A'),item('SBI wins new contract - Paper B'),item('SBIN share price - live NSE'),item('State Bank of India profit rises',80),item('TCS net loss',-1),item('RRB NTPC exam result'),item('SBI Mutual Fund invests'),item('TCS and SBI win big',2)]
        result=n.index(rows,cat,None,NOW)
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]['symbols'],['SBIN'])
        self.assertEqual(result[0]['tone'],'positive')
        self.assertEqual(result[1]['symbols'],['SBIN','TCS'])
    def test_time_and_conflicts(self):
        self.assertEqual(n.bucket([item('Profit rises'),item('Profit drops')],NOW),'unclear')
        self.assertEqual(n.bucket([item('Profit rises',24),item('Profit rises',-1)],NOW),'unclear')
        self.assertEqual(n.bucket([item('Profit rises',1),item('Profit drops',25)],NOW),'positive')
        self.assertEqual(n.bucket([item('Profit warning')],NOW),'negative')
    def test_paired_gate(self):
        db=sqlite3.connect(':memory:');db.row_factory=sqlite3.Row
        db.executescript('CREATE TABLE adaptive_forecasts(symbol,anchor,created,news,price_probs);CREATE TABLE adaptive_outcomes(symbol,anchor,verified,actual_direction);')
        price=dict(up=.35,side=.30,down=.35)
        for i in range(201):
            day=NOW-dt.timedelta(days=30-i%20)
            trial=dict(up=.55,side=.20,down=.25)
            info=dict(news33=dict(bucket='positive',trial=trial))
            db.execute('INSERT INTO adaptive_forecasts VALUES(?,?,?,?,?)',(i,str(day.date()),day.isoformat(),json.dumps(info),json.dumps(price)))
            db.execute('INSERT INTO adaptive_outcomes VALUES(?,?,?,?)',(i,str(day.date()),(day+dt.timedelta(days=1) if i!=200 else NOW+dt.timedelta(hours=1)).isoformat(),'up'))
        report=n.table(db,NOW)
        self.assertEqual(report['paired'],200)
        self.assertTrue(report['qualified'])
        self.assertFalse(n.table(db,NOW-dt.timedelta(days=15))['qualified'])
        self.assertAlmostEqual(sum(n.experiment([item('Profit rises')],NOW,price,report)['trial'].values()),1)
        self.assertIsNone(n.experiment([item('Net loss')],NOW,price,report)['trial'])
        db.close()
