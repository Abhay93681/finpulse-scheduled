import os, tempfile,json,datetime as dt
from pathlib import Path
from contextlib import closing
SPACE='abhay43/finpulse-dashboard'
def export(folder,session=None):
    import core,adaptive_learning as a
    import v3,news33,news36
    v3.init()
    state=a.overview(limit=5000)
    with closing(core.connect()) as c:
        import schedule43,feedback43,forward44
        research=v3.snapshot(c,state)
        import lab45,autopilot46
        research['lab45']=dict(**lab45.dashboard(state),**lab45.report(lab45.load(c,a.clock())))
        import intelligence47
        research['int47']=intelligence47.snapshot(c,a.stamp(a.clock()),state['anchor'])
        import quality48
        research['quality48']=quality48.snapshot(c,a.clock())
        research['autopilot46']=autopilot46.daily(lab45.load(c,a.clock()))
        research['forward44']=forward44.report(c,a.clock())
        research['schedule43']=schedule43.status()
        research['intradaySchedule46']=schedule43.status('intraday.yml','scan','backend/intraday.py')
        research['paper43']=feedback43.paper(c,a.clock())
        research['feedback43']=feedback43.state(c,a.clock())[1]
        catalogue=[dict(r) for r in c.execute('SELECT u.symbol,u.name,i.sector FROM market_universe u LEFT JOIN fp_index i USING(symbol) ORDER BY u.symbol')]
        import coverage35
        research['coverage']=coverage35.status(c,state,research['stocks'],catalogue)
        histories={}
        for symbol, in c.execute('SELECT symbol FROM prices GROUP BY symbol ORDER BY max(session) DESC,symbol NOT IN ("SBIN.NS","TCS.NS"),symbol LIMIT 500'):
            histories[symbol]=[dict(r) for r in c.execute('SELECT session,close FROM prices WHERE symbol=? ORDER BY session DESC LIMIT 252',(symbol,))][::-1]
        prices=[dict(r) for r in c.execute('SELECT p.symbol,p.session,p.close FROM prices p JOIN (SELECT symbol,max(session) AS session FROM prices GROUP BY symbol) USING(symbol,session) ORDER BY session DESC,symbol')]
        news=[dict(r) for r in c.execute("SELECT title,url,published,sentiment,score FROM news WHERE url LIKE 'https://%' ORDER BY fetched DESC LIMIT 5000")]
        now=dt.datetime.now(dt.timezone.utc)
        news=news33.index(news,catalogue,session,now)
        comparison=news33.table(c,now)
        research['events']=news36.report(c,now)
        last=c.execute("SELECT finished,status,detail FROM jobs WHERE name='scheduled_run' ORDER BY id DESC LIMIT 1").fetchone()
    if not last:raise RuntimeError('Missing batch data')
    research['lastRun46']=dict(at=last[0],status=last[1],detail=last[2],published=now.isoformat())
    result=dict(session=session,research=research,last=last[0],adaptive=state,history=histories,overview=dict(asof=now.isoformat(),comparison=comparison,catalogue=catalogue,prices=prices,news=news))
    (folder/'snapshot.json').write_text(json.dumps(result,allow_nan=False),encoding='utf8')
    (folder/'README.md').write_text('---\ntitle: FinPulse Dashboard\nsdk: static\napp_file: index.html\n---\nScheduled research dashboard.\n',encoding='utf8')
if __name__=='__main__':
    from huggingface_hub import HfApi
    from cloud import restore
    client=HfApi(token=os.environ['SPACE_TOKEN'])
    info=client.space_info(SPACE)
    if info.sdk!='static':raise RuntimeError('Expected Static HTML Space')
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['FINPULSE_DB']=str(Path(tmp)/'ledger.db')
        token=os.environ['FP_TOKEN']
        dataset=HfApi(token=token)
        data_info=dataset.dataset_info(os.environ['HF_DATASET'])
        if not data_info.private:raise RuntimeError('Use a private dataset')
        restore(os.environ['FINPULSE_DB'],revision=data_info.sha)
        folder=Path('static-ui/dist')
        from intraday import load
        token=os.environ['FP_TOKEN']
        _,state=load(dataset,os.environ['HF_DATASET'],token,info=data_info)
        export(folder,state.get('view'))
        import audit34,coverage35
        coverage35.publish_funds(folder)
        catalogue=json.loads((folder/'snapshot.json').read_text(encoding='utf8'))['overview']['catalogue']
        try:
            fallback=audit34.rss_cache(catalogue,dt.datetime.now(dt.timezone.utc))
        except Exception as exc:
            print('RSS fallback unavailable',type(exc).__name__)
            fallback={'news':[],'checked':[]}
        (folder/'rss34.json').write_text(json.dumps(fallback),encoding='utf8')
        # Merge fresh scheduled news for all clients before any browser API request.
        snap=json.loads((folder/'snapshot.json').read_text(encoding='utf8'))
        from news33 import key
        o=snap['overview']
        merged={key(n['title']):n for n in o['news']}
        for n in fallback['news']:merged.setdefault(key(n['title']),n)
        o['news']=sorted(merged.values(),key=lambda r:r['published'],reverse=True)[:2000]
        o['rssCount']=len(fallback['news'])
        (folder/'snapshot.json').write_text(json.dumps(snap,allow_nan=False),encoding='utf8')
        # The backup schedule is independent of the scan. Retry transient Space writes here.
        import time
        for attempt in range(3):
            try:
                client.upload_folder(repo_id=SPACE,repo_type='space',folder_path=str(folder),commit_message='Update FinPulse 4.7 dashboard')
                break
            except Exception as exc:
                code=getattr(getattr(exc,'response',None),'status_code',None)
                retryable=(code in (408,409,429,500,502,503,504) or type(exc).__name__ in ('ReadTimeout','ConnectTimeout','ConnectError','RemoteProtocolError'))
                if not retryable or attempt==2:raise
                print('Transient publish error; retry',attempt+1,type(exc).__name__)
                time.sleep(5*(attempt+1))
