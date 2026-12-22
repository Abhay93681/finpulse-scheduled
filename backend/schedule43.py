"""Only publish allowlisted GitHub run metadata. No runner logs or secrets."""
import os
def status(workflow="learning.yml",job="learn",step="backend/cloud.py"):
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
        runs=read('workflows/'+workflow+'/runs',dict(event='schedule',branch='main',per_page=10))['workflow_runs']
        scheduled=[r for r in runs if r['event']=='schedule' and r['head_branch']=='main' and r.get('run_attempt')==1]
        if not scheduled:return dict(state='No first-attempt schedule found in recent runs')
        latest=scheduled[0]
        out=dict(state=latest.get('conclusion') or latest['status'],at=latest['created_at'],id=int(latest['id']))
        for r in scheduled[:5]:
            jobs=read('runs/'+str(int(r['id']))+'/jobs',dict(per_page=25))['jobs']
            if any(j['name']==job and j.get('conclusion')=='success' and
                any(step in s['name'] and s.get('conclusion')=='success' for s in j.get('steps',[])) for j in jobs):
                out.update(confirmed=int(r['id']),finished=next((j.get('completed_at') or r['updated_at'] for j in jobs if j['name']==job and j.get('conclusion')=='success'),r['updated_at']))
                break
        return out
    except Exception as exc:
        return dict(state='GitHub check incomplete · '+type(exc).__name__)
