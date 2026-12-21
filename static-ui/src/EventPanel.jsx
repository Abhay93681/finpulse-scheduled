import React from 'react'
const pct=v=>Number.isFinite(v)?(v*100).toFixed(1)+'%':'—'
const fmt=x=>Number.isFinite(x)?x.toFixed(4):'—'
export default function EventPanel({d,company,stories}){
 const research=d?.research, r=research?.events
 if(!r)return null
 const stocks=research.stocks||[], stock=stocks.find(s=>s.symbol===company+'.NS'), e=stock?.event36
 const trials=stocks.filter(s=>s.event36?.trial), tagged=stocks.filter(s=>s.matched>0)
 const one=(stories||[]).filter(n=>n.symbols?.length===1&&Date.now()-Date.parse(n.published)<=48*3600000)
 return <article className="ins35"><div className="between"><h2>News impact · Next close</h2><small>{research.anchor} · {r.qualified?'Eligible for price-only forecasts':'Research only'}</small></div>
 {stories&&<p>{stories.length} recent stories before display filters · {one.length} single-company matches within 48h. The daily model uses only stories available when the forecast was saved.</p>}
 {company?<><h3>{company} · Saved evidence</h3>
 {!e?<p>{stock?'Earlier forecast without event analysis.':'Outside the daily forecast batch.'} No change to saved probabilities.</p>:<>
 <p>{stock.matched} matches · {e.events.join(' / ')||'No directional event'} · {e.reason} · {stock.model}</p>
 <small>News cutoff {new Date(e.at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST</small>
 <div className="row35">{['up','side','down'].map(k=><section key={k}><small>{k.toUpperCase()} · Price only</small><h3>{pct(e.base[k])}</h3><p>News preview {pct(e.preview39?.[k])}</p><p>Event trial {pct(e.trial?.[k])}</p><b>Published {pct(stock.horizons[1][k])}</b></section>)}</div>
 {!e.trial&&<small>The preview tests a bounded headline effect. The learned trial needs verified outcomes. Only Published counts as the saved call.</small>}</>}
 </>:<div className="row35">{[['Daily forecasts',stocks.length],['With matching news',tagged.length],['Eligible events',stocks.filter(s=>s.event36?.strength).length],['Event trials',trials.length]].map(([k,n])=><section key={k}><small>{k}</small><h2>{n}</h2></section>)}</div>}
 <p>{r.samples} verified event examples · {r.days} dates · {r.paired} paired tests across {r.sessions} dates</p>
 {r.paired>0?<div className="scroll"><table><thead><tr><th>Same forecasts</th><th>Accuracy</th><th>Brier ↓</th><th>Log loss ↓</th></tr></thead><tbody>{['price','trial'].map(k=><tr key={k}><td>{k==='price'?'Price only':'Price + events'}</td><td>{pct(r[k].accuracy)}</td><td>{fmt(r[k].brier)}</td><td>{fmt(r[k].loss)}</td></tr>)}</tbody></table></div>:<small>No verified comparison yet. Improvement is unmeasured.</small>}
 <details><summary>How the event model earns a weight</summary><p>Orders, earnings, credit, guidance and regulatory events are grouped by type. Duplicate coverage counts once per direction. Weight halves every 12 hours. Conflicting events receive no adjustment.</p><p>Training needs 30 verified event examples across 5 dates, all three outcomes and at least 5 examples of each news direction. Eligibility requires 200 paired trials across 20 dates, over 2% lower log loss, lower Brier score and no decline in accuracy. Existing active models take priority.</p></details></article>
}
