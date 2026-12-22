import datetime as dt
import unittest
from zoneinfo import ZoneInfo
import intraday45 as m
IST=ZoneInfo('Asia/Kolkata')
NOW=dt.datetime(2026,12,22,17,tzinfo=IST)
def row(d,s,y='up'):
    return dict(day=d,symbol=s,created=d+'T09:57:00+05:30',asof=d+'T09:55:00+05:30',verified=d+'T16:00:00+05:30',actual=y,probs={'down':.1,'side':.2,'up':.7},features=[float(i) for i in range(16)])
class Test45(unittest.TestCase):
    def test_first_and_pending(self):
        a=row('2026-12-21','A','down')
        b=dict(a,created=a['day']+'T10:30:00+05:30',actual='up')
        c=row('2026-12-23','A')
        d=row('2026-12-22','B')
        d.pop('actual')
        r=m.report([b,a,c,d],NOW)
        self.assertEqual(r['recorded'],2)
        self.assertEqual(r['published']['n'],1)
        self.assertEqual(r['bands'][1]['n'],1)
        self.assertEqual(r['bands'][1]['correct'],0)
        self.assertEqual(r['bands'][-1]['n'],0)
    def test_train_only_past(self):
        data=[row(f'2026-12-{date:02}',f'S{i}',m.K[i%3]) for date in (14,15,16,17,18) for i in range(36)]
        f=row('2026-12-22','A')
        published=dict(f['probs'])
        m.add_trials(data[:144]+[row('2026-12-22',f'S{i}',m.K[i%3]) for i in range(36)],[dict(forecast=f)],NOW)
        self.assertNotIn('trial45',f)
        m.add_trials(data,[dict(forecast=f)],NOW)
        self.assertTrue(m.valid(f['trial45']))
        self.assertEqual(f['probs'],published)
    def test_future_verification(self):
        r=row('2026-12-21','A')
        r['verified']='2026-12-23T16:00:00+05:30'
        self.assertEqual(m.report([r],NOW)['published']['n'],0)
