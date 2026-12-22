import React from 'react'
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—'
export default function Lab45({d,full}){
 const r=d?.research?.lab45,p=d?.session?.paper45
 if(!r)return null
 return <article className="fp40">
 <small>DAILY FORECASTS · PUBLISHED HISTORY</small>
 <h2>How often did UP calls work?</h2>
 <div className="cells40">{[['Correct UP calls',r.hits+' / '+r.up],['UP precision',pct(r.precision)],['Balanced accuracy',pct(r.balanced)],['Verified',r.verified]].map(([label,v])=><section key={label}><small>{label}</small><strong>{v}</strong></section>)}</div>
 <p>UP precision counts correct UP forecasts. Balanced accuracy gives equal weight to actual up, flat and down moves. Both measure close-to-close direction.</p>
 {full&&<>
 <h3>4.5 model comparison</h3>
 <p>{r.learned} verified training rows across {r.dates} dates · {r.paired} paired tests over {r.pairedDates} dates. Latest 60 resolved forecast dates only.</p>
 {r.scores.length?<div className="scroll"><table><thead><tr>{['Model','Accuracy','Balanced','Brier ↓','Strong UP correct'].map(s=><th key={s}>{s}</th>)}</tr></thead><tbody>{r.scores.map((x,i)=><tr key={i}><td>{['Incumbent','Logistic','Boosted trees','Blend'][i]}</td><td>{pct(x.accuracy)}</td><td>{pct(x.balanced)}</td><td>{x.brier.toFixed(4)}</td><td>{x.right} / {x.up}</td></tr>)}</tbody></table></div>:<p>Waiting for new outcomes. Training needs 300 verified 4.5 rows across 5 dates with at least 20 per class. Only subsequent forecasts can be compared.</p>}
 <p>Each paired forecast counts once. UP needs at least 60% probability and a 15-point lead for the strong subset. Historical forecasts remain unchanged. The 4.6 gate may adopt a validated blend only for new forecasts. Calibration starts after 10 paired dates and 300 pairs.</p>
 <h3>10 AM paper test · IST</h3>
 <p>{p?.trades||0} simulated entries across {p?.days||0} days · Missing fills {p?.missing||0} · Compounded net {pct(p?.net)} · Maximum drawdown {pct(p?.drawdown)}</p>
 <small>First strong UP per stock saved from 9:45 to before 10 AM. Uses the 10 AM five-minute bar open and final regular bar close. Equal weights, assumed 0.20% costs, missing fills excluded. No live orders.</small>
 </>}
 </article>
}
