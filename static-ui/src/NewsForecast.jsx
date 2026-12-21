import React,{useState} from 'react'
import './forecast.css'
const pct=v=>Number.isFinite(v)?(100*v).toFixed(1)+'%':'—'
const score=x=>Number.isFinite(x)?x.toFixed(4):'—'
export default function NewsForecast({d,compact=false}){
 const [query,setQuery]=useState('')
 const research=d?.research
 if(!research)return null
 const batch=research.stocks||[], report=research.news40
 const eligible=batch.filter(s=>s.event36?.version===40&&s.event36?.preview39)
 const term=query.trim().toUpperCase().replace(/\.NS$/,'').replace(/^SBI$/,'SBIN')
 const id=term==='BHARAT ELECTRONICS'||term==='BHARAT ELECTRONICS LIMITED'?'BEL':term
 const exact=batch.find(s=>s.symbol.split('.')[0]===id)
 const selected=exact?[exact]:id==='BEL'?[]:(term?batch.filter(s=>s.symbol.split('.')[0]===term||(s.name||'').toUpperCase().includes(term)):eligible)
 .sort((a,b)=>Number(b.symbol===term+'.NS')-Number(a.symbol===term+'.NS')||Math.abs(b.event36?.strength||0)-Math.abs(a.event36?.strength||0))
 const n=report?.n||0
 return <article className="fp40">
 <div className="between"><div><small>DAILY RESEARCH · {research.anchor||'Awaiting close'}</small><h2>Price + news forecast</h2></div><span className="paper40">Paper test only</span></div>
 <p>Next close vs the dated close, beyond ±0.5%. A morning purchase has a different entry price. No live quote or trade instruction.</p>
 <div className="cells40">{[['Daily estimates',batch.length],['News forecasts',eligible.length],['Verified pairs',n],['News accuracy',n?pct(report?.news?.accuracy):'Pending']].map(([label,v])=><section key={label}><small>{label}</small><strong>{v}</strong></section>)}</div>
 {!compact&&<p>{report?.pending??eligible.filter(x=>x.pending).length} pending news comparisons · {report?.excluded??0} excluded. Only matched, verified next-session closes count. {n===0?'No verified result yet.':''}</p>}
 {!compact&&<div className="tools"><input aria-label="Daily news forecast search" placeholder="Ticker or company" value={query} onChange={e=>setQuery(e.target.value)}/>{['BEL','SBI','TCS','RELIANCE',''].map(k=><button key={k} onClick={()=>setQuery(k)}>{k||'All events'}</button>)}</div>}
 {selected.slice(0,compact?2:10).map(s=>{
 const e=s.event36,p=e?.version===40?e.preview39:null
 const rows=[...(p?[['Price',e.base],['+ News',p]]:[]),['Published',s.horizons?.[1]],...(!compact&&term?[['5 sessions',s.horizons?.[5]],['20 sessions',s.horizons?.[20]]]:[])]
 const symbol=s.symbol.split('.')[0]
 const conflict=symbol==='TCS'&&(s.headlines||[]).some(h=>/\b(?:Tecsys|Container Store|TCS\s*:\s*(?:CA|US)|TCS\.(?:TO|L)|(?:TSX|TSXV|NYSE|NASDAQ|LSE)\s*:\s*TCS)\b/i.test(h.title))
 const links=(s.headlines||[]).filter(h=>/^https:\/\//i.test(h.url))
 return <section className="event40" key={s.symbol}>
 <b>{symbol} · ₹{s.close.toFixed(2)}</b> <small>{s.name||''}</small>
 {conflict&&<p role="alert">Foreign ticker detected in archived evidence. Treat this news comparison as unreliable. Saved history is unchanged.</p>}
 <p>{p?e.events.join(' · '):(e?.reason||'No qualifying event')+' · No separate news forecast.'} · {s.matched||0} matching headlines · {s.pending?'Pending':'Archived'}</p>
 <div className="grid40"><small>Forecast</small><small>Up</small><small>Side</small><small>Down</small>
 {rows.map(([k,v])=><React.Fragment key={k}><b>{k}</b>{['up','side','down'].map(z=><span key={z}>{pct(v?.[z])}</span>)}</React.Fragment>)}</div>
 {!compact&&<><small>Published = 1 session · — = estimate unavailable</small>
 <details open={Boolean(term)}><summary>Evidence at forecast time</summary>
 {!links.length&&<p>No saved headlines for this forecast. New articles do not change the saved prediction.</p>}
 {links.map(h=><p key={h.url}><a href={h.url} target="_blank" rel="noreferrer">{h.title}</a></p>)}
 {(e?.at||s.created)&&<small>Cutoff {new Date(e?.at||s.created).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})} IST · Headlines may include neutral context.</small>}
 </details>
 {term&&<a href={'https://news.google.com/search?hl=en-IN&gl=IN&ceid=IN:en&q='+encodeURIComponent((s.name||symbol)+' shares NSE')} target="_blank" rel="noreferrer">Latest {symbol} headlines ↗</a>}</>}
 </section>})}
 {!selected.length&&<p>{term?research.coverage?.reasons?.[id+'.NS']||'No match in this daily batch.':'No eligible company events in this batch. A new forecast needs a completed close and clear, timely evidence.'}</p>}
 {selected.length>10&&!compact&&<p>Showing 10 of {selected.length}. Search for another company.</p>}
 {!compact&&n>0&&<p>Across {report.sessions} dates, news had lower Brier error on {report.wins}. Price → news accuracy {pct(report.price.accuracy)} → {pct(report.news.accuracy)} · Brier {score(report.price.brier)} → {score(report.news.brier)}. Lower Brier is better.</p>}
 <small>+ News is a separate experiment saved before the outcome. Published is the official ledger forecast. {n?'Results cover only matched events.':'No measured news advantage yet.'}</small></article>
}
