"""Forward-only paired research. Comparable observations share an exact issue time."""
import datetime as dt
import json,math
from news36 import evaluate

def calibration(db,now):
    from model41 import report
    return report(db,now)

def review(db,now):
    rows=[]
    cutoff=now.astimezone(dt.timezone.utc).isoformat()
    for day,news,actual in db.execute("""SELECT f.anchor,f.news,o.actual_direction
      FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
      WHERE o.actual_direction IN ('up','down','side') AND o.verified>f.created
      AND o.verified<=? AND o.session>f.anchor AND json_extract(f.news,'$.event36.preview39') IS NOT NULL
      ORDER BY f.anchor DESC,f.symbol LIMIT 100000""",(cutoff,)):
        event=json.loads(news)['event36']
        if event.get('version')!=40 or not event.get('strength'):continue
        rows.append((day,event['base'],actual,event['preview39']))
    dated={}
    for row in rows:dated.setdefault(row[0],[]).append(row)
    pending,excluded=db.execute("""SELECT count(*) FILTER (WHERE o.symbol IS NULL),count(*) FILTER (WHERE o.symbol IS NOT NULL AND o.actual_direction IS NULL)
        FROM adaptive_forecasts f LEFT JOIN adaptive_outcomes o USING(symbol,anchor)
        WHERE json_extract(f.news,'$.event36.version')=40 AND json_extract(f.news,'$.event36.preview39') IS NOT NULL AND f.created<=?""",(cutoff,)).fetchone()
    return dict(pending=pending,excluded=excluded,n=len(rows),sessions=len(dated),price=evaluate(rows,1),news=evaluate(rows,3),
                wins=sum(evaluate(g,3)['brier']<evaluate(g,1)['brier'] for g in dated.values()))

def blend(probs,labels):
    # Shrink towards smoothed historical frequencies, more for smaller samples.
    n=len(labels)
    alpha=80/(80+n)
    return {k:(1-alpha)*probs.get(k,0.)+alpha*(1+labels.count(i))/(n+3)
            for i,k in enumerate(('down','side','up'))}

def missing(groups,t):
    g=groups.get(str(t.date()))
    if not groups:return 'Price feed unavailable or no valid bars'
    if g is None:return 'No completed bar today'
    if len(g)<2:return 'Waiting for two completed bars'
    if t-g.index[-1]>=dt.timedelta(minutes=20):return 'Delayed price feed'
    if g.index[0].strftime('%H:%M')!='09:15' or g.index[-1]-g.index[0]!=dt.timedelta(minutes=5*(len(g)-1)):
        return 'Opening bar or intermediate bar missing'
    if g.Volume.iloc[-1]<=0:return 'No reported volume on last bar'
    return 'Insufficient comparable sessions or outside forecast window'
