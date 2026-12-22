import React from 'react'
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—'
export default function Intraday45({view}){
 const r=view?.audit45
 if(!r)return null
 const p=r.published
 return <article className="fp40"><small>INTRADAY · FIRST FORECAST PER STOCK PER SESSION</small><h2>Verified directional performance</h2>
 <div className="cells40">{[['Verified',p.n+' / '+r.recorded],['Sessions',r.days],['Accuracy',pct(p.accuracy)],['Balanced accuracy',pct(p.balanced)]].map(([label,v])=><section key={label}><small>{label}</small><strong>{v}</strong></section>)}</div>
 <div className="scroll"><table><thead><tr>{['Direction','Actual','Calls','Correct','Precision','Recall'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{Object.entries(p.direction).map(([k,x])=><tr key={k}><td>{k}</td><td>{x.actual}</td><td>{x.calls}</td><td>{x.correct}</td><td>{pct(x.calls?x.correct/x.calls:null)}</td><td>{pct(x.recall)}</td></tr>)}</tbody></table></div>
 <h3>Directional probability audit</h3><div className="scroll"><table><thead><tr><th>Minimum score</th><th>Verified calls</th><th>Correct</th><th>Observed accuracy</th></tr></thead><tbody>{r.bands.map(x=><tr key={x.threshold}><td>{pct(x.threshold)}</td><td>{x.n}</td><td>{x.correct}</td><td>{pct(x.n?x.correct/x.n:null)}</td></tr>)}</tbody></table></div>
 <p>Thresholds are nested, not independent. Zero calls means no evidence, not 100% accuracy.</p>
 <h3>Forward model trial</h3><p>{r.pairedBase.n} paired outcomes over {r.pairedDays} sessions. Requires 150 unique verified examples and 5 prior sessions with at least 20 examples per class to train.</p>
 {r.pairedBase.n>0&&<p>Incumbent / trial accuracy {pct(r.pairedBase.accuracy)} / {pct(r.pairedTrial.accuracy)} · Balanced {pct(r.pairedBase.balanced)} / {pct(r.pairedTrial.balanced)} · Brier {r.pairedBase.brier.toFixed(4)} / {r.pairedTrial.brier.toFixed(4)}</p>}
 <p>Trial mixes regularized logistic regression, boosted trees and the published probability. Historical predictions remain unchanged. Only newly issued estimates may use the blend after the 4.6 gate passes.</p></article>
}
