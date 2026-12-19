import React,{useState} from 'react'
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—'
export default function Audit({d}){
 const [cost,C]=useState('20')
 const a=d?.research?.audit
 if(!a)return <article>Waiting for 3.4 diagnostics.</article>
 const valid=cost!==''&&Number(cost)>=0&&Number(cost)<=1000
 return <><article><h2>Live accuracy check</h2>
 <p>{a.sessions} completed target sessions · {a.signalCount} verified directional signals · Signal accuracy {pct(a.signalAccuracy)}</p>
 {a.models.map(m=><p key={m.model}>{m.model} · {m.n} verified · {pct(m.accuracy)} correct</p>)}
 <h3>Do confidence levels match results?</h3>
 {!a.bins.length&&<p>Waiting for the next completed close and daily verification. Pending forecasts stay out of accuracy.</p>}
 {a.bins.map(b=><div className="headline" key={b.low}><b>{b.low}–{b.low+10}% · {b.n} forecasts</b><p>Mean confidence {pct(b.pred)} · Observed accuracy {pct(b.actual)} {b.n<30?'· Small sample':''}</p></div>)}
 <p>All verified daily forecasts grouped by the highest class probability. Different models and dates are pooled.</p>
 <h3>Forecast → actual</h3>
 {Object.entries(a.mistakes).map(([key,n])=><p key={key}>{key} · {n} misses</p>)}
 {!Object.keys(a.mistakes).length&&<p>No recorded misses yet.</p>}
 </article><article><h2>Paper trading · Long only</h2>
 <p>Strong UP calls with an observed next open. Simulated entry at that open and exit at the same close. Each trade has equal weight.</p>
 <label>Round-trip cost in basis points <input type="number" min="0" max="1000" value={cost} onChange={e=>C(e.target.value)}/></label>
 <p>{a.trades} trades · Mean gross {pct(a.gross)} · Mean after costs {valid&&a.trades?pct(a.gross-Number(cost)/10000):'—'}</p>
 {!valid&&<p>Enter a cost from 0 to 1,000.</p>}
 <small>100 basis points = 1%. Only newly verified rows with open prices qualify. Simulated fills may differ from actual trades.</small></article></>
}
