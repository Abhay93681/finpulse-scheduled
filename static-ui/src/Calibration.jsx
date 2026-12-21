import React from 'react'
const fmt=x=>Number.isFinite(x)?x.toFixed(4):'—'
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—'
export default function Calibration({d}){
 const c=d?.research?.cal41
 if(!c)return null
 const ready=c.rows>=60&&c.sessions>=3
 return <article className="fp40">
  <div className="between"><div><small>FORWARD TEST · LAST 30 RESOLVED DATES</small><h2>Probability calibration</h2></div>
  <span className="paper40">{c.qualified?'Eligible for next run':ready?'Awaiting validation':'Collecting outcomes'}</span></div>
  <p>Last daily run · <b>{d.research.trigger&&d.research.trigger!=='Unknown'?d.research.trigger:'Older batch · source was not saved'}</b></p>
  <p>Each saved forecast is compared with a version adjusted for past errors. Only resolved outcomes count. Each date has equal weight in the scores below.</p>
  <div className="cells40">{[['Training rows',c.rows],['Training dates',c.sessions],['Paired outcomes',c.n],['Paired dates',c.days]].map(([k,v])=><section key={k}><small>{k}</small><strong>{v}</strong></section>)}</div>
  {c.n>0?<div className="grid40"><b>Model</b><b>Accuracy</b><b>Brier</b><b>Log loss</b>
  {[['Original',c.control],['Adjusted',c.trial]].map(([k,v])=><React.Fragment key={k}><span>{k}</span><span>{pct(v.accuracy)}</span><span>{fmt(v.brier)}</span><span>{fmt(v.loss)}</span></React.Fragment>)}</div>:<p>No paired results yet. Training needs 60 resolved examples, three dates and all three directions. Comparison begins with new forecasts after training.</p>}
  <small>Lower Brier and log loss are better. The adjustment must pass 300 pairs over 15 dates, improve log loss by over 2% and lower Brier without reducing overall or balanced accuracy. Dates with lower loss: {c.wins}/{c.days}.</small>
 </article>
}
