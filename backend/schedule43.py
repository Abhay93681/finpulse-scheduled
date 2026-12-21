"""Only publish allowlisted GitHub run metadata. No runner logs or secrets."""
import os
def status():
    import requests
    token=os.getenv('FP_ACTIONS_READ')
    repo=os.getenv('GITHUB_REPOSITORY','')
    if not token or repo.lower()!='abhay93681/finpulse-scheduled':
        return {'state':'GitHub check unavailable'}
    def read(path,params):
        r=requests.get('https://api.github.com/repos/'+repo+'/actions/'+path,
            headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json'},
            params=params,timeout=(3,7),allow_redirects=False)
        r.raise_for_status()
        return r.json()
    try:
        runs=read('workflows/learning.yml/runs',dict(event='schedule',branch='main',per_page=10))['workflow_runs']
        scheduled=[r for r in runs if r['event']=='schedule' and r['head_branch']=='main' and r.get('run_attempt')==1]
        if not scheduled:return dict(state='No first-attempt schedule found in recent runs')
        latest=scheduled[0]
        out=dict(state=latest.get('conclusion') or latest['status'],at=latest['created_at'],id=int(latest['id']))
        for r in [r for r in scheduled if r.get('conclusion')=='success'][:3]:
            jobs=read('runs/'+str(int(r['id']))+'/jobs',dict(per_page=25))['jobs']
            if any(j['name']=='learn' and j.get('conclusion')=='success' and
                any('backend/cloud.py' in s['name'] and s.get('conclusion')=='success' for s in j.get('steps',[])) for j in jobs):
                out.update(confirmed=int(r['id']),finished=r['updated_at'])
                break
        return out
    except Exception as exc:
        return dict(state='GitHub check incomplete · '+type(exc).__name__)
