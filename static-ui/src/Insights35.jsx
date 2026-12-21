import React,{useEffect,useState} from 'react'
import './insights35.css'
const pct=x=>Number.isFinite(x)?(100*x).toFixed(1)+'%':'—'

export function Coverage({d}){
 const c=d?.research?.coverage
 if(!c)return null
 const l=d.learning, paired=l?.challenger?.rows||0
 return <article className="ins35"><div className="between"><h2>Forecast coverage</h2><small>{d.anchor} · {c.scored} of {c.listed} listings · {c.listed?(100*c.scored/c.listed).toFixed(2)+'%':'—'}</small></div>
 <div className="row35">{[1,5,20].map(h=><section key={h}><small>{h} trading session{h>1?'s':''}</small><h2>{c.counts[h]} estimates</h2><progress max={c.listed||1} value={c.counts[h]}/></section>)}</div>
 <p>99% target · {Math.ceil(.99*c.listed)} forecasts · {Math.max(0,Math.ceil(.99*c.listed)-c.scored)} still needed</p>
 <p>Scan attempts {c.attempted??'—'} · NSE report days {d.research?.run?.bulkDays??'—'} · Bulk history symbols {d.research?.run?.bulkSymbols??'—'}</p>
 <p>Last daily run · {d.research?.trigger==='Unknown'||!d.research?.trigger?'Older batch · source was not saved':d.research.trigger} {d.research?.runId&&' · GitHub run '+d.research.runId}</p>
 <p>Archive · {d.research?.run?.archiveStatus||'No diagnostics saved for this batch'}</p>
 <small>Bulk estimates use unadjusted exchange closes. Missing series, corporate actions and provider delays can affect coverage and verification.</small>
 <p>SBIN · {c.reasons['SBIN.NS']} &nbsp; / &nbsp; TCS · {c.reasons['TCS.NS']}</p>
 <small>{c.unresolved} older daily forecasts still pending. Missing prices and insufficient history can reduce coverage.</small>
 <details><summary>Learning progress &amp; data gaps</summary>
 <p>Training outcomes {l?.training_rows||0} / 60 minimum · {l?.training_sessions||0} / 3 sessions minimum · Classes observed {l?.classes?.join(', ')||'none'}</p>
 <p>{paired} paired outcomes across {l?.shadow_sessions||0} sessions. {paired?'Baseline accuracy '+pct(l.price?.accuracy)+' · Challenger '+pct(l.challenger?.accuracy):'Learning gains are unmeasured.'}</p>
 <div className="scroll" style={{maxHeight:220}}>{Object.entries(c.reasons).filter(([,r])=>r!=='Recorded').map(([s,r])=><p key={s}>{s} · {r}</p>)}</div>
 </details></article>
}

export function NavFinder(){
 const [rows,set]=useState(null),[q,Q]=useState(''),[n,N]=useState(0),[version,V]=useState(0)
 useEffect(()=>{
  let alive=true
  set(null)
  fetch('./nav35.json',{cache:'no-store',signal:AbortSignal.timeout(15000)}).then(r=>{if(!r.ok)throw Error();return r.json()})
  .then(x=>{if(alive)set(Array.isArray(x.rows)?x.rows:[])}).catch(()=>{if(alive)set([])})
  return()=>{alive=false}
 },[version])
 const terms=q.trim().toLowerCase().split(/\s+/)
 const results=(rows||[]).filter(([id,name])=>terms.every(t=>(id+' '+name).toLowerCase().includes(t)))
 return <article className="ins35"><div className="between"><h2>AMFI · NAV directory</h2><small>{rows===null?'Loading…':results.length+' of '+rows.length+' schemes'}</small></div>
 <div className="tools"><input aria-label="Search AMFI directory" placeholder="Fund name, plan or code" value={q} onChange={e=>{Q(e.target.value);N(0)}}/>
 <button onClick={()=>N(n-10)} disabled={!n}>Previous</button><button onClick={()=>N(n+10)} disabled={n+10>=results.length}>Next</button></div>
 {rows?.length===0?<p>NAV report unavailable. Saved comparisons remain below. <button onClick={()=>V(version+1)}>Retry</button></p>:rows&&(!results.length?<p>No matching AMFI scheme.</p>:<div className="scroll"><table><thead><tr><th>Scheme and plan</th><th>NAV</th><th>As of</th></tr></thead><tbody>{results.slice(n,n+10).map(([id,name,nav,day])=><tr key={id}><td className="scheme">{name}<br/><small>{id}</small></td><td>₹{nav.toFixed(4)}</td><td>{day}</td></tr>)}</tbody></table></div>)}
 <small>Latest available NAV per scheme at publication. Only tracked plans below include historical metrics.</small></article>
}

export function Compare({symbols,d}){
 const rows=symbols.map(s=>d?.research?.stocks?.find(r=>r.symbol===s+'.NS'))
 return <section className="ins35"><h3>{symbols.join(' vs ')} · {d?.research?.anchor}</h3>
 <p>Estimated chance of closing more than 0.5% above the anchor at each horizon.</p>
 <div className="row35">{symbols.map((s,i)=><section key={s}><b>{s}</b>
 {(()=>{const row=d?.session?.rows?.find(r=>r.symbol===s), f=row?.forecast
 return <p>{f&&Date.parse(f.expires)>Date.now()&&Date.parse(f.asof)<=Date.now()?'Intraday at '+new Date(f.asof).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata'})+' IST ↑ '+pct(f.probs.up)+' ↓ '+pct(f.probs.down):row?.reason||'No current intraday forecast'} · {row?.news?.length||0} cached headlines</p>})()}
 {rows[i]?<>
 {[1,5,20].map(h=><p key={h}>{h} session ↑ {pct(rows[i].horizons[h]?.up)} · ↓ {pct(rows[i].horizons[h]?.down)}</p>)}
 <small>Daily volatility {pct(rows[i].technical?.volatility)} · {rows[i].matched} matched headlines</small></>:<p>{d?.research?.coverage?.reasons?.[s+'.NS']||'No saved estimate'}</p>}</section>)}</div>
 <p>These estimates can be wrong. Compare only matching horizons.</p></section>
}
