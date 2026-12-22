"""Check the durable ledger, not an Actions preflight success status."""
import datetime as dt
import sqlite3,tempfile,os
from contextlib import closing
from pathlib import Path
from zoneinfo import ZoneInfo

def check(c,day,last_slot):
    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {'jobs','adaptive_forecasts','adaptive_outcomes','market_universe'}<=tables:return False,'Ledger not initialized'
    latest=c.execute("SELECT finished,status FROM jobs WHERE name='scheduled_run' ORDER BY id DESC LIMIT 1").fetchone()
    success=bool(latest and latest[1]=='success' and str(dt.datetime.fromisoformat(latest[0]).astimezone(ZoneInfo('Asia/Kolkata')).date())==day)
    current=c.execute("SELECT count(*) FROM adaptive_forecasts JOIN market_universe USING(symbol) WHERE anchor=?",(day,)).fetchone()[0]
    listed=c.execute('SELECT count(*) FROM market_universe').fetchone()[0]
    pending=c.execute("SELECT count(*) FROM adaptive_forecasts LEFT JOIN adaptive_outcomes USING(symbol,anchor) WHERE anchor<? AND adaptive_outcomes.symbol IS NULL",(day,)).fetchone()[0]
    # Final slot is disaster recovery, not another full run after a successful batch.
    skip=bool(success and current and (last_slot or (listed and current>=.99*listed and pending==0)))
    return skip,f'{day} IST: {current}/{listed} recorded; {pending} older pending; saved run success={success}'

if __name__=='__main__':
    from huggingface_hub import HfApi
    from cloud import restore
    api=HfApi(token=os.environ['FP_TOKEN'])
    info=api.dataset_info(os.environ['HF_DATASET'])
    if not info.private:raise RuntimeError('Private dataset required')
    day=str(dt.datetime.now(ZoneInfo('Asia/Kolkata')).date())
    with tempfile.TemporaryDirectory() as folder:
        source=Path(folder)/'restore.db'
        skip,msg=False,'No saved daily ledger'
        if restore(source,optional=True,revision=info.sha):
            with closing(sqlite3.connect(source)) as c:
                skip,msg=check(c,day,os.getenv('FP_SLOT')=='11 16 * * 1-5')
                # quality48 is stdlib-only at import, so recovery needs no ML dependencies.
                from quality48 import review_needed
                if skip and review_needed(c,day):
                    skip=False
                    msg+='; historical learning review missing'
    print(msg, 'Already completed; skipping extra scan' if skip else 'Retrying daily work')
    with open(os.environ['GITHUB_OUTPUT'],'a') as out:print('skip='+str(skip).lower(),file=out)
