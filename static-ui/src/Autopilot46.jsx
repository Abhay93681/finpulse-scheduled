import React from 'react'
const time=s=>s&&Number.isFinite(Date.parse(s))?new Date(s).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Not yet recorded'
const pct=p=>Number.isFinite(p)?(p*100).toFixed(1)+'%':'—'
function Run({label,r}){
 return <div className="headline"><b>{label} · {r?.state||'Unconfirmed'}</b><p>Last automatic trigger {time(r?.at)}</p>
 {r?.confirmed?<p>Last completed calculation {time(r.finished)} · <a href={'https://github.com/Abhay93681/finpulse-scheduled/actions/runs/'+r.confirmed} target="_blank" rel="noreferrer">View scheduled run</a></p>:<p>No scheduled calculation independently confirmed yet.</p>}</div>
}
function Gate({name,r}){
 return <section className="headline"><h3>{name}</h3><b>{r?.eligible?'Validated challenger eligible for new forecasts':'Incumbent / waiting for evidence'}</b>
 <p>{r?.reason||'Waiting for scheduled research'} · {r?.n||0}/{r?.minPairs||300} verified pairs · {r?.days||0}/{r?.minDays||20} sessions</p>
 {r?.base&&r?.trial&&<p>Incumbent / challenger accuracy {pct(r.base.accuracy)} / {pct(r.trial.accuracy)} · Balanced {pct(r.base.balanced)} / {pct(r.trial.balanced)} · Session wins {r.wins}/{r.days}</p>}
 </section>
}
export default function Autopilot46({d,system}){
 const r=d?.research
 return <article className="fp40"><h2>Automatic learning & model health</h2>
 <p>Scheduled jobs collect, verify, retrain and publish without a manual refresh. Older forecasts are locked. If a challenger fails the forward gate or recent performance deteriorates, new calls use the incumbent.</p>
 <div className="cells40"><section><small>Daily forecast anchor</small><strong>{r?.anchor||'—'}</strong></section>
 <section><small>Dashboard snapshot</small><strong style={{fontSize:'1rem'}}>{time(r?.lastRun46?.published)}</strong></section>
 <section><small>Last daily calculation</small><strong style={{fontSize:'1rem'}}>{time(r?.lastRun46?.at)}</strong><small>{r?.lastRun46?.status||'Unconfirmed'}</small></section>
 <section><small>Last intraday snapshot</small><strong style={{fontSize:'1rem'}}>{time(d?.session?.at)}</strong></section></div>
 {!r?.lastRun46&&<p>Waiting for the first 4.6 data export.</p>}
 <Gate name="Daily ensemble" r={r?.autopilot46}/><Gate name="Intraday ensemble" r={d?.session?.autopilot46}/>
 <small>Eligibility requires 300 forward pairs, 20 resolved sessions, adequate examples of all classes, better day-weighted loss and Brier, no overall or balanced accuracy decline, and no recent deterioration. Estimates remain experimental.</small>
 {system&&<><h3>Automatic run evidence</h3><Run label="Daily" r={r?.schedule43}/><Run label="Intraday" r={r?.intradaySchedule46}/><p>Daily learning scheduled at 16:17, 19:29 and 21:41 IST on weekdays. The market scan has independent automatic slots; dashboard recovery runs on its own schedule. GitHub delays, free-tier limits and source outages can prevent a fresh update.</p><a href="https://github.com/Abhay93681/finpulse-scheduled/actions" target="_blank" rel="noreferrer">Open GitHub Actions</a></>}
 </article>
}
