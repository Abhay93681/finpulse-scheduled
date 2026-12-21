import {signal} from './Desk'
import React,{useEffect,useState} from 'react'

const time=s=>new Date(s).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})
const pct=x=>(100*x).toFixed(1)+'%'
const signed=x=>(x>0?'+':'')+x.toFixed(2)+'%'
function nextScan(ms){
 const india=new Date(ms+19800000)
 for(let i=0;i<2;i++){
  const d=new Date(india)
  d.setUTCDate(india.getUTCDate()+i)
  const slots=[0,6].includes(d.getUTCDay())?[420,1260]:[420,480,510,540,560,565,570,585,600,615,630,645,660,675,690,705,720,735,750,765,780,795,810,825,840,855,870,885,900,945,977,1097,1260]
  for(const m of slots){
   const target=d.setUTCHours(0,m,0,0)-19800000
   if(target>ms)return time(target)+' IST · in '+Math.ceil((target-ms)/60000)+' min'
  }
 }
}
export default function Session({view,go}){
 const [limit,L]=useState(15)
 const [now,setNow]=useState(Date.now), [q,Q]=useState('')
 useEffect(()=>{const id=setInterval(()=>setNow(Date.now()),5000);return ()=>clearInterval(id)},[])
 const rows=view?.rows||[]
 const fresh=r=>r.forecast&&Date.parse(r.forecast.asof)<=now&&Date.parse(r.forecast.expires)>now
 const available=rows.filter(fresh)
 const matches=rows.filter(r=>(r.symbol+' '+r.name).toLowerCase().includes(q.trim().toLowerCase().replace(/\.ns$/,''))).sort((a,b)=>Number(Boolean(fresh(b)))-Number(Boolean(fresh(a))))
 const head=<article className="brief"><div className="between"><h2>Morning & intraday</h2>{go&&<button onClick={()=>go('Intraday')}>Open intraday →</button>}</div>
 <p>{view?view.phase+' · '+time(view.at)+' IST · '+available.length+'/'+rows.length+' recent forecasts':'Waiting for the first morning workflow'}</p>
 <small>Next scheduled run · {nextScan(now)} · Publishing can be delayed</small>
 {view&&now-Date.parse(view.at)>900000&&<p role="status">Older snapshot · Check the last scan time before using these estimates.</p>}
 {!available.length&&<p>No fresh intraday forecasts. Check the dated daily outlook for prior-session research. A completed five-minute bar and sufficient history are required.</p>}</article>
 if(go||!view)return head
 return <>{head}<article><h2>Global markets · {view.indices.length}/5</h2><small>Missing · {['S&P 500','Nasdaq','Nikkei','Hang Seng','Nifty 50'].filter(k=>!view.indices.some(i=>i.name===k)).join(', ')||'None'}</small><p>Daily changes from the previous bar. Latest session may be incomplete.</p>
 <div className="indices">{view.indices.map(i=><div key={i.name}>{i.name}<b style={{color:i.move>=0?'var(--up)':'var(--down)'}}>{signed(i.move)}</b><small>{i.day}</small></div>)}{!view.indices.length&&'Index data unavailable'}</div></article>
 <article><h2>Sector pulse</h2><p>Median move from open for sampled groups with at least three recent stocks. Signals require ≥60% and a 15-point lead.</p>
 <div className="indices">{[...new Set(available.filter(x=>x.forecast.sectorMove!=null).map(x=>x.sector))].map(k=><div key={k}>{k}<b>{signed(available.find(x=>x.sector===k&&x.forecast.sectorMove!=null).forecast.sectorMove)}</b></div>)}</div>{!available.some(x=>x.forecast.sectorMove!=null)&&<small>Waiting for comparable intraday bars</small>}</article><section className="pair">{['up','down'].map(k=>{
 const top=available.filter(r=>signal(r.forecast.probs).toLowerCase()===k).sort((a,b)=>b.forecast.probs[k]-a.forecast.probs[k]).slice(0,5)
 return <article key={k}><h3>Top 5 · {k} to 15:30 IST</h3>{top.map(r=><button className="sessionPick" key={r.symbol} onClick={()=>Q(r.symbol)}>{r.symbol}<small>{time(r.forecast.asof)}</small><b>{pct(r.forecast.probs[k])}</b></button>)}{!top.length&&<p>No signal above the threshold</p>}</article>})}</section>
 <article><div className="between"><h2>Company briefing</h2><input aria-label="Intraday search" placeholder="Search tracked companies" value={q} onChange={e=>{Q(e.target.value);L(15)}}/></div>
 <p>{rows.filter(r=>r.feed).length}/{rows.length} latest feed checks successful · Headlines from the 48 hours before the scan. Feed checks rotate. Context influences estimates only when the challenger qualifies.</p>
 <p>From the displayed bar to the final 5-minute bar. Up above +0.5%, down below −0.5%, otherwise sideways. Baseline estimates use 12 similar prior sessions by opening move, recent momentum and volume with smoothing. Delayed data, not live quotes.</p>
 {!matches.length&&<p>No match in this watchlist.</p>}
 {matches.slice(0,limit).map(r=>{const f=r.forecast;return <div className="headline" key={r.symbol}><h3>{r.symbol} · {r.name}</h3><small>{r.sector} · {r.checked?'Feed checked '+time(r.checked)+' IST':'Feed check pending'}</small>
 {fresh(r)?<><p>₹{f.price.toFixed(2)} · {time(f.asof)} IST · From open {signed(f.move)} · Volume {f.volume.toLocaleString('en-IN')}</p>
 <div className="indices">{['up','side','down'].map(k=><div key={k}>{k}<b>{pct(f.probs[k])}</b></div>)}</div>
 {f.impact39&&<div><b>News effect · {f.impact39.applied?'Applied':f.impact39.strength?'Experiment only':'Unchanged'}</b>
 <p>{f.impact39.events.join(' / ')||'No event'} · {f.impact39.reason}</p>
 {f.impact39.strength!==0&&<p>Before → news estimate · Up {pct(f.impact39.before.up)} → {pct(f.impact39.after.up)} · Down {pct(f.impact39.before.down)} → {pct(f.impact39.after.down)}</p>}</div>}
 <p>{signal(f.probs)} · {f.model} · {f.risk} variability · Historical return SD {f.sigma.toFixed(2)}% over {f.samples} sessions · Expires {time(f.expires)} IST</p></>:<p>{f?'Expired bar · '+time(f.asof)+' IST':r.reason||'No eligible intraday bar or forecast'}</p>}
 {r.news.map(n=><p key={n.url}><a href={n.url} target="_blank" rel="noreferrer">{n.title}</a> · {n.tone} · {n.method||'headline rules'} · {time(n.at)} IST</p>)}
 {!r.news.length&&<small>{!r.checked?'Waiting for rotation':r.feed?'No matching headlines':'News feed unavailable'}</small>}</div>})}{limit<matches.length&&<button onClick={()=>L(limit+15)}>Show more · {matches.length-limit} remaining</button>}</article>
 <article><h2>Intraday verification</h2><p>{view.total} recorded · {view.verified} verified · Accuracy {view.verified?pct(view.correct/view.verified):'not measured'}</p>
 {view.impact39&&<><h3>Does news help?</h3><p>{view.impact39.count} paired outcomes · {view.impact39.days} prior sessions · {view.impact39.active?'News adjustments enabled':'Testing separately'}</p>
 <p>Accuracy before → after news · {view.impact39.count?pct(view.impact39.base.accuracy)+' → '+pct(view.impact39.test.accuracy):'Not measured'}</p>
 <small>First eligible comparison per stock per day. Activation requires 200 pairs across 20 sessions, both news directions, all outcomes, lower Brier score, over 2% lower log loss and no decline in accuracy.</small></>}
 <small>Multiple forecasts per stock can overlap. The daily learning ledger is separate.</small>
 {view.recent.map(r=><p key={r.symbol+r.asof}>{r.symbol} · {time(r.asof)} IST · {r.call} → actual {r.actual} · ₹{r.price.toFixed(2)} → ₹{r.end_price.toFixed(2)}</p>)}</article></>
}
