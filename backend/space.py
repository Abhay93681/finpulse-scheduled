import os,threading,time,logging
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from cloud import restore
import core
from main import app
from huggingface_hub import HfApi

def sync():
    current=None
    while True:
        try:
            info=HfApi(token=os.environ['FP_TOKEN']).dataset_info(os.environ['HF_DATASET'])
            if not info.private:raise ValueError('Expected private dataset')
            if info.sha!=current and any(f.rfilename=='ledger.db.gz' for f in info.siblings):
                dest=Path('/tmp')/('fp-'+info.sha+'.db')
                restore(dest,revision=info.sha)
                previous=core.DB
                core.DB=dest
                current=info.sha
                if previous.name.startswith('fp-'):
                    time.sleep(60)
                    for suffix in ('','-wal','-shm'):Path(str(previous)+suffix).unlink(missing_ok=True)
        except Exception as e:logging.warning('Snapshot sync failed: %s',type(e).__name__)
        time.sleep(300)

@app.on_event('startup')
def start_sync():threading.Thread(target=sync,daemon=True).start()

app.mount('/',StaticFiles(directory='/app/frontend/dist',html=True),name='ui')
