"""Display-only resilience. Public cache is never fed to training."""
import datetime as dt
from intelligence32 import news_time
OPTIONAL=('Yahoo','GDELT')
def previous(space,token):
    try:
        from huggingface_hub import hf_hub_download
        from pathlib import Path
        import json
        f=Path(hf_hub_download(repo_id=space,repo_type='space',filename='pulse37.json',token=token,force_download=True))
        if f.stat().st_size>5000000:return {}
        x=json.loads(f.read_text(encoding='utf8'))
        if isinstance(x,dict) and isinstance(x.get('news'),list) and isinstance(x.get('resume',{}),dict):return x
    except Exception as e:print('Display cache unavailable',type(e).__name__)
    return {}

def merge(old,now,fetch,sources,validate):
    from concurrent.futures import ThreadPoolExecutor
    resume={};status={};run=[]
    for tag in OPTIONAL:
        until=news_time(old.get('resume',{}).get(tag,''))
        if until and now<until<=now+dt.timedelta(hours=24):
            resume[tag]=until.isoformat()
            status[tag]='Cooling down until '+until.strftime('%H:%M UTC')+' · RSS fallback'
    for spec in sources():
        if spec[0] not in resume:run.append(spec)
    fresh=[]
    with ThreadPoolExecutor(max_workers=3) as workers:
        for tag,msg,rows in workers.map(fetch,run):
            status[tag]=msg
            if tag in OPTIONAL and ('429' in msg or 'Timeout' in msg or 'ConnectionError' in msg):
                resume[tag]=(now+dt.timedelta(hours=4 if '429' in msg else 2)).isoformat()
            fresh.extend(rows)
    for tag in OPTIONAL:status.setdefault(tag,'Scheduled pause · RSS fallback')
    fresh=validate(fresh,now)
    oldrows=[r for r in old.get('news',[]) if isinstance(r,dict) and r.get('source') in ('Google News RSS','Yahoo RSS','GDELT')]
    allrows=validate(fresh+oldrows,now)[:1400]
    links={x['url'] for x in fresh}
    old_count=sum(r['url'] not in links for r in allrows)
    return dict(at=now.isoformat(),status=status,news=allrows,resume=resume,retained=old_count,received=len(fresh))
