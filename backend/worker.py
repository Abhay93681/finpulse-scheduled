from core import connect,init,now,DB
from apscheduler.schedulers.blocking import BlockingScheduler
from contextlib import closing
from data_engine import init_data,collect_prices,collect_news,collect_nav,sentiment,run_job
from ai_engine import init_ai, explain_news
from research import init_research, evaluate
from prediction_engine import init_predictions, verify_predictions
from optimization import init_optimization, optimize
from confidence import scan_job
from funds import init_funds, collect_funds
from market_scanner import init_market, refresh_universe, scan_batch
from forward_ledger import init_ledger,verify_forward
from adaptive_learning import init_adaptive,record_adaptive,verify_adaptive
from company_feed import collect_company_news
from apscheduler.executors.pool import ThreadPoolExecutor
import sqlite3,logging,datetime as dt
logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
def heartbeat():
 with closing(connect()) as c,c: c.execute('INSERT INTO heartbeat VALUES(1,?) ON CONFLICT(id) DO UPDATE SET updated=excluded.updated',(now(),))
def backup():
 target=DB.parent/'backups'; target.mkdir(exist_ok=True)
 with closing(connect()) as source, closing(sqlite3.connect(target/'latest.tmp.db')) as dest: source.backup(dest)
 (target/'latest.tmp.db').replace(target/'latest.db')
 return 'SQLite snapshot'
if __name__=='__main__':
 init(); init_data(); init_ai(); init_research(); init_predictions(); init_optimization(); init_funds(); init_market(); init_ledger(); init_adaptive(); heartbeat()
 scheduler=BlockingScheduler(timezone='Asia/Kolkata',executors={'default':ThreadPoolExecutor(10),'heartbeat':ThreadPoolExecutor(1)},job_defaults={'coalesce':True,'max_instances':1,'misfire_grace_time':300})
 scheduler.add_job(heartbeat,'interval',seconds=60,id='heartbeat',executor='heartbeat')
 scheduler.add_job(run_job,'cron',hour=2,args=[backup],id='backup',misfire_grace_time=3600)
 for fn,minutes in [(collect_prices,60),(collect_news,5),(collect_funds,720),(sentiment,10)]:
  scheduler.add_job(run_job,'interval',minutes=minutes,args=[fn],id=fn.__name__,next_run_time=dt.datetime.now(dt.timezone.utc))
 scheduler.add_job(run_job,'interval',minutes=15,args=[collect_company_news],id='company_news',next_run_time=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=2))
 scheduler.add_job(run_job,'interval',minutes=15,args=[explain_news],id='explain_news')
 scheduler.add_job(run_job,'interval',days=7,args=[evaluate],id='evaluate',next_run_time=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=5))
 # Legacy five-stock forecast generation retired; existing records remain verifiable.
 scheduler.add_job(run_job,'interval',minutes=60,args=[verify_predictions],id='verify',next_run_time=dt.datetime.now(dt.timezone.utc))
 # Adaptive learner trains inside each new forecast batch from verified adaptive outcomes.
 scheduler.add_job(run_job,'interval',days=7,args=[optimize],id='optimization',next_run_time=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=10))
 scheduler.add_job(run_job,'interval',minutes=15,args=[scan_job],id='confidence_scan')
 scheduler.add_job(run_job,'interval',days=1,args=[refresh_universe],id='universe',next_run_time=dt.datetime.now(dt.timezone.utc))
 scheduler.add_job(run_job,'interval',minutes=5,args=[scan_batch],id='market_batch',next_run_time=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=1))
 scheduler.add_job(run_job,'interval',minutes=5,args=[record_adaptive],id='adaptive_record',next_run_time=dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=30))
 scheduler.add_job(run_job,'interval',minutes=5,args=[verify_adaptive],id='adaptive_verify',next_run_time=dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=15))
 scheduler.add_job(run_job,'interval',minutes=30,args=[verify_forward],id='forward_verify',next_run_time=dt.datetime.now(dt.timezone.utc))
 logging.info('FinPulse background worker online')
 scheduler.start()
