import test_adaptive as old
from test_adaptive import T0,T1
from unittest.mock import patch
import adaptive_learning as a,core,v3,json
import pandas as pd
from contextlib import closing
import unittest
from pathlib import Path
class V3(unittest.TestCase):
 setUp=old.PipelineTests.setUp
 tearDown=old.PipelineTests.tearDown
 history=old.PipelineTests.history
 def test_batch(self):
    from publish_dashboard import export
    v3.init()
    with closing(core.connect()) as c,c:
        c.execute("INSERT INTO fp_index VALUES('SBIN.NS',50,'Banks')")
        c.execute("INSERT INTO jobs(name,finished,status) VALUES('scheduled_run',?,'success')",(T0.isoformat(),))
    sel=v3.select('2026-12-18')
    a.record_adaptive(self.history,lambda:T0,selection=sel,feed_ok=set())
    with closing(core.connect()) as c:
        self.assertEqual(c.execute('SELECT count(*) FROM fp_long').fetchone()[0],14)
        self.assertEqual(c.execute('SELECT count(*) FROM adaptive_forecasts').fetchone()[0],7)
        self.assertEqual(c.execute('SELECT count(*) FROM fp_research').fetchone()[0],7)
        self.assertEqual(v3.select('2026-12-18'),[])
    export(Path(self.tmp.name))
    result=json.loads((Path(self.tmp.name)/'snapshot.json').read_text())
    self.assertEqual(len(result['research']['stocks']),7)
    bank=next(r for r in result['research']['stocks'] if r['symbol']=='SBIN.NS')
    self.assertEqual(bank['matched'],1);self.assertEqual(bank['sector'],'Banks')
    self.assertEqual(set(bank['horizons']),{'1','5','20'})
    with closing(core.connect()) as c,c:
        rows=c.execute("SELECT * FROM fp_long WHERE symbol='SBIN.NS'").fetchall()
        dates=pd.bdate_range('2026-12-18',periods=21).strftime('%Y-%m-%d').tolist()
        d=pd.DataFrame({'session':dates,'Close':[bank['close']*(1+i*.01) for i in range(21)]})
        v3.settle(c,rows,dates[:5],d)
        self.assertEqual(c.execute('SELECT count(*) FROM fp_results').fetchone()[0],0)
        v3.settle(c,rows,dates[:6],d)
        self.assertEqual(c.execute('SELECT count(*) FROM fp_results').fetchone()[0],1)
        v3.settle(c,rows,dates,d)
        self.assertEqual(c.execute('SELECT count(*) FROM fp_results').fetchone()[0],2)
        self.assertEqual(c.execute('SELECT count(*) FROM adaptive_outcomes').fetchone()[0],0)
    import os
    if os.environ.get('FP_TEST_EXPORT'):Path(os.environ['FP_TEST_EXPORT']).write_text(json.dumps(result))
 def test_rotation(self):
    v3.init()
    with closing(core.connect()) as c,c:
        c.executemany('INSERT INTO market_universe VALUES(?,?,?,NULL)',[(f'ZZ{i}.NS','Test','NSE') for i in range(250)])
        c.execute("INSERT INTO fp_index VALUES('ZZ99.NS',50,'Test')")
    sel=v3.select('2026-12-18')
    self.assertEqual(len(sel),120);self.assertIn('ZZ99.NS',[x['symbol'] for x in sel])
    with closing(core.connect()) as c,c:
        c.executemany('INSERT INTO fp_rotation VALUES(?,?)',[(x['symbol'],'2026-12-18') for x in sel])
    self.assertFalse(v3.select('2026-12-18'))
    self.assertNotEqual([r['symbol'] for r in sel],[r['symbol'] for r in v3.select('2026-12-21')])
