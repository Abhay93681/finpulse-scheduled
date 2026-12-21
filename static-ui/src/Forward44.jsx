import React from 'react'
const pct=x=>Number.isFinite(x)?(100*x).toFixed(2)+'%':'—'
export default function Forward44({data:m,full}){
 const notice=<p role="status"><strong>Paper trading only</strong> · {m?m.n+' verified 4.4 comparisons over '+m.dates+' dates.':'Waiting for 4.4 data.'} Live profitability is unproven. Rankings are experimental.</p>
 if(!full||!m)return notice
 return <article className="fp40">
 <small>FINPULSE 4.4 · LAST 60 RESOLVED FORECAST DATES</small>
 <h2>Forward comparison</h2>{notice}
 <p>Only forecasts saved with the new model before the outcome count here. All three rows use the same stocks and dates. Each date carries equal weight.</p>
 <div className="grid40"><b>Model</b><b>Accuracy</b><b>Brier</b><b>Log loss</b>
 {['Published','Trial','120-session frequency'].map((k,i)=><React.Fragment key={k}><b>{k}</b><span>{pct(m.scores[i].accuracy)}</span><span>{m.scores[i].brier?.toFixed(4)??'—'}</span><span>{m.scores[i].loss?.toFixed(4)??'—'}</span></React.Fragment>)}</div>
 <p>{m.passes?'Trial cleared the research comparison. No automatic promotion.':'Improvement unconfirmed.'} Lower trial log loss than published on {m.wins} of {m.dates} dates. Requires 300 comparisons over 20 dates, wins on most dates and better accuracy, Brier and log loss than both alternatives.</p>
 <h3>Strong directional calls</h3>
 <p>Correct {m.hits} / {m.signals} · Accuracy {pct(m.hits/m.signals)} · Share of verified forecasts {pct(m.signals/m.n)} · No signal {m.n-m.signals}. Requires UP or DOWN at 60% or more with a 15 percentage point lead.</p>
 <h3>Trial portfolio · strong UP only</h3>
 <p>Compounded net return {pct(m.net)} · Maximum drawdown {pct(m.drawdown)} · {m.days} active days · {m.missing} missing fills.</p>
 <small>Simulated next open to close, equal weights, 0.20% assumed round-trip costs. Missing fills excluded. Drawdown uses end-of-day balances. A 10 AM entry may differ.</small>
 <details><summary>Next trial weights</summary><p>{Object.entries(m.weights).map(([k,x])=>k+' '+pct(x)).join(' · ')}</p><p>Weights adapt to verified errors. If no qualifying event or adaptive estimate exists, that component uses the published estimate.</p></details>
 </article>
}
