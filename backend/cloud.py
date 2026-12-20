import os,sqlite3,gzip,shutil,tempfile
from pathlib import Path
from contextlib import closing

def restore(dest, optional=False,revision=None):
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import EntryNotFoundError
    try:
        path=hf_hub_download(repo_id=os.environ['HF_DATASET'],filename='ledger.db.gz',repo_type='dataset',
            revision=revision,token=os.environ['FP_TOKEN'],force_download=True)
    except EntryNotFoundError:
        if optional:return False
        raise
    with gzip.open(path,'rb') as src,open(dest,'wb') as out:shutil.copyfileobj(src,out)
    with closing(sqlite3.connect(dest)) as db:
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Invalid snapshot')
    return True

def publish(source,parent):
    from huggingface_hub import HfApi
    with tempfile.TemporaryDirectory() as tmp:
        saved=Path(tmp)/'copy.db'
        with closing(sqlite3.connect(source)) as db,closing(sqlite3.connect(saved)) as out:db.backup(out)
        with open(saved,'rb') as f,gzip.open(str(saved)+'.gz','wb') as z:shutil.copyfileobj(f,z)
        HfApi(token=os.environ['FP_TOKEN']).upload_file(path_or_fileobj=str(saved)+'.gz',path_in_repo='ledger.db.gz',
          repo_id=os.environ['HF_DATASET'],repo_type='dataset',commit_message='Scheduled FinPulse snapshot',parent_commit=parent)

def batch():
    import core,main,adaptive_learning as a,data_engine as data,market_scanner as market
    from huggingface_hub import HfApi
    from company_feed import collect_company_news
    import datetime as dt
    # Only run on an isolated, fresh runner.
    local=a.clock().astimezone(a.IST)
    if not (local.weekday()<5 and local.hour>=16):raise RuntimeError('Run between 16:00 and midnight IST on weekdays')
    if not os.environ.get('GITHUB_ACTIONS'):raise RuntimeError('Run via the workflow')
    api=HfApi(token=os.environ['FP_TOKEN'])
    info=api.dataset_info(os.environ['HF_DATASET'])
    if not info.private:raise RuntimeError('Use a private dataset')
    saved=Path('restore.db')
    if any(f.rfilename=='ledger.db.gz' for f in info.siblings):
        restore(saved,revision=info.sha)
        with closing(sqlite3.connect(saved)) as src,closing(core.connect()) as dst:src.backup(dst)
        saved.unlink()
    a.init_adaptive()
    for fn in [market.refresh_universe,data.collect_prices,data.collect_news]:
        data.run_job(fn)
    import v3
    # Existing intraday state is read only. Never write dashboard data back to the ledger.
    try:
        import intraday,news36
        revision,state=intraday.load(api,os.environ['HF_DATASET'],os.environ['FP_TOKEN'])
        if revision!=info.sha:raise RuntimeError('Dataset changed during scan')
        with closing(core.connect()) as c,c:
            print('Additional cached headlines',news36.import_cache(c,state,a.clock()))
    except Exception as exc:print('Optional intraday news skipped',type(exc).__name__)
    v3.run(local.date().isoformat())
    with closing(core.connect()) as c,c:
        c.execute("DELETE FROM news WHERE fetched<?",(a.stamp(a.clock()-dt.timedelta(days=10)),))
        c.execute("INSERT INTO jobs(name,started,finished,status,detail) VALUES(?,?,?,?,?)",
            ('scheduled_run',core.now(),core.now(),'success','Batch finished. Check coverage in Learning lab.'))
    publish(core.DB,info.sha)
    if not a.overview()['today_count']:raise RuntimeError('No forecasts for today. Check holiday or upstream data availability.')

if __name__=='__main__':batch()
