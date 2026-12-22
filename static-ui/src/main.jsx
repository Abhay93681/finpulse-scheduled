import Portfolio48,{Learning48} from './Portfolio48'
import Intelligence47 from './Intelligence47'
import Autopilot46 from './Autopilot46'
import Intraday45 from './Intraday45'
import Lab45 from './Lab45'
import Forward44 from './Forward44'
import Evidence43 from './Evidence43'
import Calibration from './Calibration'
import NewsForecast from './NewsForecast'
import {Coverage,NavFinder} from './Insights35'
import EventPanel from './EventPanel'
import Audit from './Audit34'
import NewsDesk from './NewsDesk'
import {Directory,Assistant,FundDesk,Quality,signal} from './Desk'
import Session from './Session'
import React,{useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {BriefcaseBusiness,Activity,LayoutDashboard,ChartCandlestick,ChartNoAxesCombined,Newspaper,Bot,Wallet,FlaskConical,SlidersHorizontal,Server,PanelLeft,Sun,Moon,RefreshCw,Search,ArrowUpRight,ArrowDownRight,CheckCheck,Target,Layers,Clock3,ChevronRight,Star,Menu,X} from 'lucide-react'
import '@fontsource-variable/manrope/index.css'
import './style.css'
const BASE=(import.meta.env.DEV?(import.meta.env.VITE_API_URL||'http://localhost:8000'):'').replace(/\/$/,'')
const feeds=new Set()
let cached,loading,at=0
async function request(url){
 if(!cached||Date.now()-at>60000){
  if(!loading)loading=fetch('./snapshot.json',{cache:'no-store',signal:AbortSignal.timeout(20000)}).then(r=>{if(!r.ok)throw Error('Snapshot unavailable');return r.json()}).then(v=>{cached=v;at=Date.now()}).finally(()=>{loading=null})
  await loading
 }
 const u=new URL(url,location.origin),q=u.searchParams,symbol=q.get('symbol'),filter=(q.get('q')||'').toLowerCase()
 const rows=cached.adaptive.rows.filter(r=>r.symbol.toLowerCase().includes(filter)||r.anchor.includes(filter))
 const offset=Number(q.get('offset')||0),limit=Number(q.get('limit')||50)
 const result={'/api/system/status':{jobs:[{id:1,name:'scheduled_run',status:cached.research?.lastRun46?.status||'unknown',detail:cached.research?.lastRun46?.detail,finished:cached.last}]},'/api/data/overview':cached.overview,'/api/data/history':{symbol,rows:cached.history[symbol]||[]},'/api/learning/adaptive':{...cached.adaptive,session:cached.session,research:cached.research,rows:rows.slice(offset,offset+limit),matching:rows.length},'/api/predictions/forward':{rows:[]}}[u.pathname]
 return {ok:true,json:async()=>result}
}
function useFeed(path,interval=30000){
 const [data,D]=useState(null),[error,E]=useState('')
 useEffect(()=>{
  D(null);E('')
  if(!path)return
  let active=true,pending
  function load(){
   if(pending)return pending
   pending=(async()=>{
    try{
     const r=await request(BASE+path)
     if(!r.ok)throw Error('HTTP '+r.status)
     const value=await r.json()
     if(active){D(value);E('')}
     return true
    }catch(err){if(active)E(err.message);return false}
    finally{pending=null}
   })()
   return pending
  }
  feeds.add(load);load()
  const timer=setInterval(load,interval)
  return ()=>{active=false;clearInterval(timer);feeds.delete(load)}
 },[path,interval])
 return [data,error]
}
const money=n=>n==null?'—':'₹'+n.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2})
const ticker=s=>s?.replace(/\.(NS|BO)$/,'')
const nav=['Overview','Intraday','Markets','Predictions','Stock research','News','Learning lab','AI Assistant','Mutual funds','Portfolio','System']
const icons=[LayoutDashboard,Clock3,ChartCandlestick,ChartNoAxesCombined,Bot,Newspaper,FlaskConical,Bot,Wallet,BriefcaseBusiness,Server]
function Refresh(){
 const [busy,B]=useState(false),[message,M]=useState('')
 async function refresh(){
  at=0;B(true);M('Updating…')
  const results=await Promise.allSettled([...feeds].map(fn=>fn()))
  const ok=results.every(r=>r.status==='fulfilled'&&r.value)
  M(ok?'Checked '+new Date().toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit',second:'2-digit',timeZone:'Asia/Kolkata'})+' IST':'Some data failed to refresh')
  B(false)
 }
 return <div className="refresh"><small role="status">{message}</small><button className="primary" title="Reload dashboard data from the API" disabled={busy} onClick={refresh}><RefreshCw className={busy?'spin':''}/>{busy?'Refreshing':'Refresh'}</button></div>
}
function Chart({symbol}){
 const [range,R]=useState('3M'),[hover,H]=useState(null)
 const [d,error]=useFeed(symbol?'/api/data/history?symbol='+encodeURIComponent(symbol):null)
 const rows=d&&d.symbol===symbol?d.rows.slice(-({'1M':21,'3M':63,'6M':126,'1Y':252}[range])):[]
 const last=rows.at(-1),active=rows[hover]||last
 const change=active&&rows[0].close?100*(active.close/rows[0].close-1):null
 const values=rows.map(r=>r.close),lo=Math.min(...values),hi=Math.max(...values),span=hi-lo||1
 const x=i=>12+610*i/Math.max(1,rows.length-1),y=v=>20+196*(hi-v)/span
 const line=rows.map((r,i)=>(i?'L':'M')+x(i)+' '+y(r.close)).join(' ')
 const pos=rows[hover]?hover:rows.length-1
 return <article className="graph"><div className="between"><h2>{ticker(symbol)||'Price history'} <small>Daily bars</small></h2><div className="range">{['1M','3M','6M','1Y'].map(k=><button key={k} aria-pressed={k===range} onClick={()=>{R(k);H(null)}}>{k}</button>)}</div></div>
 <div className={'price '+(change<0?'negative':'positive')}><strong>{money(active?.close)}</strong>{change!=null&&<span>{change>=0?'+':''}{change.toFixed(2)}%</span>}<small>{active?.session}</small></div>
 {rows.length>1?<svg className={change<0?'negative':'positive'} viewBox="0 0 710 253" role="img" aria-label={symbol+' daily closing prices'} onPointerLeave={()=>H(null)} onPointerMove={ev=>{const b=ev.currentTarget.getBoundingClientRect();H(Math.max(0,Math.min(rows.length-1,Math.round(((ev.clientX-b.left)*710/b.width-12)/610*(rows.length-1)))))}}>
 <defs><linearGradient id="shade" x1="0" x2="0" y1="0" y2="1"><stop stopColor="currentColor" stopOpacity=".26"/><stop offset="1" stopColor="currentColor" stopOpacity="0"/></linearGradient></defs>
 {[0,1,2,3,4].map(i=><g key={i}><path d={'M12 '+(20+49*i)+'h610'} stroke="var(--line)" strokeDasharray="4 4"/><text x="706" y={25+49*i} textAnchor="end">{(hi-i*span/4).toFixed(2)}</text></g>)}
 <path d={line+' L622 216 L12 216 Z'} fill="url(#shade)"/><path d={line} fill="none" stroke="currentColor" strokeWidth="2.7" strokeLinejoin="round"/>
 <path d={'M'+x(pos)+' 20V216'} stroke="currentColor" strokeDasharray="4 4" opacity=".5"/><circle cx={x(pos)} cy={y(active.close)} r="5" fill="currentColor" stroke="var(--panel)" strokeWidth="2"/>
 {[0,1,2,3,4].map(i=><text key={i} x={12+152.5*i} y="245" textAnchor={i===0?'start':i===4?'end':'middle'}>{rows[Math.round(i*(rows.length-1)/4)].session.slice(5)}</text>)}</svg>:<div className="empty"><ChartCandlestick/>{error?'History unavailable. Try Refresh.':symbol&&!d?'Loading prices…':'Waiting for daily price history'}</div>}
 </article>
}
function Overview({data,d,go}){
 const prices=data?.prices||[]
 const [symbol,S]=useState(''),[favorites,F]=useState(()=>{try{return JSON.parse(localStorage.getItem('fp-watch')||'[]')}catch{return []}})
 const current=symbol||prices[0]?.symbol
 function toggle(s){let v=favorites.includes(s)?favorites.filter(x=>x!==s):[...favorites,s];F(v);localStorage.setItem('fp-watch',JSON.stringify(v))}
 return <>
 <section className="stats">{[['Forecasts',d?.total,Layers],['Verified',d?.verified,CheckCheck],['Pending',d?.pending,Clock3],['Accuracy',d?.accuracy==null?'—':pct(d.accuracy),Target]].map(([name,v,I])=><button key={name} onClick={()=>go('Learning lab')}><div><small>{name}</small><strong>{typeof v==='number'?v.toLocaleString('en-IN'):v??'—'}</strong></div><i><I/></i></button>)}</section>
 <section className="focus"><Chart key={current} symbol={current}/><article className="stocks"><div className="between"><h2>Tracked stocks</h2><button className="link" onClick={()=>go('Markets')}>Markets <ChevronRight/></button></div>
 <div className="stockslist">{[...prices].sort((a,b)=>Number(favorites.includes(b.symbol))-Number(favorites.includes(a.symbol))).map(r=><div className="stock" key={r.symbol}><button aria-label={'Watch '+r.symbol} aria-pressed={favorites.includes(r.symbol)} onClick={()=>toggle(r.symbol)}><Star/></button><button aria-pressed={current===r.symbol} onClick={()=>S(r.symbol)}>{ticker(r.symbol)}<span>{money(r.close)}<small>{r.session}</small></span></button></div>)}
 {!prices.length&&<div className="empty">Waiting for a scheduled snapshot</div>}</div></article></section>
 <Ranks d={d}/><article><div className="between"><h2>Market headlines</h2><button className="link" onClick={()=>go('News')}>News <ChevronRight/></button></div>{data?.news?.slice(0,5).map(n=><div className="headline" key={n.url}>{/^https?:\/\//i.test(n.url)?<a href={n.url} target="_blank" rel="noreferrer">{n.title}</a>:n.title}<small>{n.published}</small></div>)}{!data?.news?.length&&<p>Waiting for headlines</p>}</article></>
}
function Ranks({d}){
 const [now,tick]=useState(Date.now)
 useEffect(()=>{const timer=setInterval(()=>tick(Date.now()),30000);return()=>clearInterval(timer)},[])
 const end=new Date(d?.anchor+'T15:30:00+05:30')
 end.setUTCDate(end.getUTCDate()+1)
 while([0,6].includes(end.getUTCDay()))end.setUTCDate(end.getUTCDate()+1)
 const expired=now>=end.getTime()
 return <><div className="between sectionTitle"><h2>Next-session outlook</h2><small>{d?.anchor?'Based on '+d.anchor:'Awaiting forecasts'}</small></div>
 {d?.research?.feedback43&&!d.research.feedback43.better&&<p role="status">Paper test only · No established improvement from the new learner. Next-close estimates do not measure profit from a morning entry.</p>}
 {expired&&<p role="status">Previous session estimates · closed for new signals. Waiting for fresh data.</p>}<small className="coverage">Latest daily batch · {d?.today_count??"—"} recorded / {d?.universe??"—"} catalogued · {d?.today_unavailable??"—"} unavailable</small><section className="pair">{['up','down'].map((k,i)=>{const Icon=i?ArrowDownRight:ArrowUpRight;return <article key={k} className={i?'negative':'positive'}><h3><Icon/>Top 5 {i?'downward':'upward'} estimates</h3>
 {d?.[k]?.map(r=><div className="rank" key={r.symbol}><b>{ticker(r.symbol)}<br/><small>{expired?'Historical':signal(r.probs)}</small></b><small>{money(r.close)}</small><div><i style={{width:pct(r.probs[k])}}/></div><strong>{pct(r.probs[k])}</strong></div>)}
 {!d?.[k]?.length&&<p>No pending estimates for this session.</p>}</article>})}</section>
 <small className="note">Ranked by estimated chance of a move beyond ±0.5%. A ranking can have no signal. Signals require ≥60% and a 15-point lead. Estimates are experimental.</small></>
}
function Research({d}){
 const research=d?.research
 const [term,setTerm]=useState(''),[sector,setSector]=useState(''),[h,H]=useState(1),[selected,S]=useState(''),[question,Q]=useState('Outlook')
 if(!research?.stocks?.length)return <article>Waiting for the first forecast snapshot.</article>
 const {stocks,run,anchor,report}=research
 const sectors=[...new Set(stocks.map(s=>s.sector).filter(Boolean))].sort()
 const query=term.trim().toUpperCase().replace(/\.NS$/,'').replace(/^SBI$/,'SBIN').replace(/^BHARAT ELECTRONICS( LIMITED)?$/,'BEL')
 const exact=stocks.find(s=>s.symbol===query+'.NS')
 const fields=stocks.filter(s=>(!sector||s.sector===sector)&&(exact?s===exact:query!=='BEL'&&(s.symbol+' '+(s.name||'')).toUpperCase().includes(query)))
 const sorted=fields.sort((a,b)=>(b.horizons[h]?.up||0)-(a.horizons[h]?.up||0))
 const stock=sorted.find(s=>s.symbol===selected)||sorted[0]
 const p=stock?.horizons[h],t=stock?.technical||{}
 const order=p?Object.keys(p).sort((a,b)=>p[b]-p[a]):[]
 const diff=p?p[order[0]]-p[order[1]]:0
 const matched=stocks.filter(s=>s.matched).length
 const fmt=(v,n=2)=>Number.isFinite(v)?v.toFixed(n):'—'
 const lines=stock?{
 Outlook:p?'The model ranks '+order[0]+' first at '+pct(p[order[0]])+'. The gap to '+order[1]+' is '+fmt(diff*100,1)+' percentage points. '+(diff<.1?'The two leading estimates are close.':''):'No forecast recorded for this horizon.',
 News:stock.matched?stock.counts.positive+' positive, '+stock.counts.negative+' negative and '+stock.counts.uncertain+' uncertain headline matches. '+(h===1&&['news-blend-v1','adaptive-v1','events-v36'].includes(stock.model)?'This model uses news features.':'The displayed model uses prices and technical data only.'):'No company headlines matched. News may be missing.',
 Risk:'20-session daily volatility: '+pct(t.volatility)+'. '+(report[h]?'Verified outcomes for this horizon: '+report[h].verified+'.':'Verified next-session outcomes: '+d.verified+'.')+' Model estimates can be wrong.'
 }:{}
 return <><article><div className="between"><h2>Stock research</h2><small>Close of {anchor} · {stocks.length} companies</small></div>
 <p>{matched} companies with news · {run.feeds??'—'} successful company feeds · {run.method||'Earlier batch'} · Index lists: {run.index||'unavailable'}</p>
 <div className="tools"><input aria-label="Search batch" placeholder="Company or ticker" value={term} onChange={e=>{setTerm(e.target.value);S('')}}/><select aria-label="Industry" value={sector} onChange={e=>{setSector(e.target.value);S('')}}><option value="">All industries</option>{sectors.map(k=><option key={k}>{k}</option>)}</select><div className="range">{[1,5,20].map(k=><button key={k} aria-pressed={h===k} onClick={()=>H(k)}>{k} session{k===1?'':'s'}</button>)}</div></div>
 {h!==1&&!stocks.some(s=>s.horizons[h])&&<p role="status">No estimates for this horizon in the saved batch. The next completed daily scan will try again. Older forecasts stay unchanged.</p>}<p>Change from the anchor close over {h} trading session{h===1?'':'s'}. Up above +0.5%, down below −0.5%, otherwise sideways. Estimates are experimental.</p>
 {h!==1&&<p>{report[h].verified} verified · {report[h].excluded} excluded · Accuracy {pct(report[h].accuracy)} · Technical model</p>}
 <div className="labgrid"><div className="scroll shortlist">{sorted.map(s=><button key={s.symbol} aria-pressed={stock===s} onClick={()=>S(s.symbol)}><b>{ticker(s.symbol)}</b><small>{s.horizons[h]?'Up '+pct(s.horizons[h].up) :h===1?'Awaiting data':!run.limit?'Earlier batch · no estimate':'Insufficient data'}</small></button>)}{!stock&&<p>No match in this batch. Clear filters or check a future batch.</p>}</div>
 {stock&&<div className="detail"><div className="between"><h2>{stock.name||stock.symbol}</h2><strong>{money(stock.close)}</strong></div><p>{stock.symbol} · {stock.sector||'Industry unavailable'} · {h===1?stock.model:'Technical model'}</p>
 {p&&<div className="prob">{['up','side','down'].map(k=><div key={k} className={k==='up'?'positive':k==='down'?'negative':''}>{k} <b>{pct(p[k])}</b><div><i style={{width:pct(p[k])}}/></div></div>)}</div>}
 <div className="tools">{['Outlook','News','Risk'].map(k=><button key={k} aria-pressed={question===k} onClick={()=>Q(k)}>{k}</button>)}</div>
 <p role="status">{lines[question]}</p>
 {t.range20&&<p>20-session close range · {t.range20} · Volume vs prior 20 sessions {fmt(t.volumeRatio)}×</p>}
 {h===1&&t.walk&&<div className="headline"><b>Historical walk-forward · Price baseline</b><p>{t.walk.n} tests · Accuracy {pct(t.walk.accuracy)} · Most frequent class benchmark {pct(t.walk.baseline)} · Brier {fmt(t.walk.brier,3)}</p><small>Three consecutive 20-session tests. Separate from verified live results.</small></div>}
 <small>RSI 14 · {fmt(t.rsi,1)} &nbsp; MACD / price · {pct(t.macd)} &nbsp; Volume / 20-day average · {fmt(t.volume)}×</small>
 {stock.headlines.map(n=><div className="headline" key={n.url}><a href={n.url} target="_blank" rel="noreferrer">{n.title}</a><small>{n.label} · {n.method} · {n.published}</small></div>)}</div>}</div></article>
 <article><h2>Industry outlook</h2><p>Average estimated upward probability among sampled stocks with an industry label. {h} session horizon.</p>
 {sectors.map(k=>{const values=stocks.filter(s=>s.sector===k&&s.horizons[h]).map(s=>s.horizons[h].up);return values.length?<div className="between sector" key={k}><button onClick={()=>{setTerm('');S('');setSector(k);window.scrollTo(0,0)}}>{k}</button><small>{values.length} stocks · {pct(values.reduce((a,b)=>a+b,0)/values.length)}</small></div>:null})}{!sectors.length&&<p>Industry data unavailable in this batch.</p>}</article></>
}
function Mistakes({d}){const rows=d?.research?.errors||[];return <article><h2>Recent missed forecasts</h2>{rows.length?<div className="scroll"><table><thead><tr>{['Ticker','Forecast date','Predicted','Observed','Move','Session'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={r.symbol+r.anchor}><td>{r.symbol}</td><td>{r.anchor}</td><td>{r.direction}</td><td>{r.actual_direction}</td><td>{r.move}%</td><td>{r.session}</td></tr>)}</tbody></table></div>:<p>No verified misses recorded yet.</p>}</article>}

function App(){
 const [page,P]=useState('Overview'),[theme,T]=useState(()=>localStorage.getItem('fp-theme')||'dark'),[collapsed,C]=useState(false),[open,O]=useState(false)
 const [d,ae]=useFeed('/api/learning/adaptive?limit=1',30000),[s,error]=useFeed('/api/system/status',15000),[data,de]=useFeed('/api/data/overview')
 useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('fp-theme',theme)},[theme])
 function go(n){P(n);O(false);window.scrollTo(0,0)}
 return <div className={'shell '+(collapsed?'collapsed ':'')+(open?'open':'')}>
 {open&&<button aria-label="Close menu" className="scrim" onClick={()=>O(false)}/>}
 <aside><div className="brand"><i><Activity/></i><span>FinPulse <em>4.8</em></span></div>
 <nav>{nav.map((n,i)=>{const Icon=icons[i];return <React.Fragment key={n}>{[0,4,7].includes(i)&&<small>{i===0?'Workspace':i===4?'Research':'Tools'}</small>}<button title={n} aria-label={n} aria-current={page===n?'page':undefined} onClick={()=>go(n)}><Icon/><span>{n}</span></button></React.Fragment>})}</nav>
 <button className="worker" onClick={()=>go('System')} title="Worker status"><i className={s?.worker_online&&!error?'online':''}/><span>{error?'API unavailable':!s?'Connecting…':'Scheduled runs'}</span></button></aside>
 <main><header><button className="desktop" aria-label="Toggle sidebar" onClick={()=>C(!collapsed)}><PanelLeft/></button><button className="mobile" aria-label="Open navigation" onClick={()=>O(true)}><Menu/></button><h1>{page}</h1><Refresh/><button aria-label="Switch theme" onClick={()=>T(theme==='dark'?'light':'dark')}>{theme==='dark'?<Sun/>:<Moon/>}</button></header><p>Last daily job · {s?.jobs?.[0]?.finished?new Date(s.jobs[0].finished).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST':'Loading…'}</p>
 {(error||de||ae)&&<p role="alert">Data connection failed. Check the API and refresh. Saved values may be stale.</p>}
 {['Overview','Predictions','Intraday','AI Assistant','Stock research','Learning lab'].includes(page)&&<Forward44 data={d?.research?.forward44} full={page==='Learning lab'}/>}
 {['Overview','Learning lab','System'].includes(page)&&<Autopilot46 d={d} system={page==='System'}/>}
 {['Learning lab','Predictions'].includes(page)&&<Intelligence47 d={d}/>}
 {page==='Intraday'&&<Intelligence47 d={d} intraday/>}
 {['Overview','Learning lab'].includes(page)&&<Lab45 d={d} full={page==='Learning lab'}/>}
 {['Intraday','Learning lab'].includes(page)&&<Intraday45 view={d?.session}/>}
 {page==='Intraday'&&<Session view={d?.session}/>}
 {page==='Overview'&&<Session view={d?.session} go={go}/>}
 {page==='Overview'&&<Overview data={data} d={d} go={go}/>}
 {['Overview','Predictions','Learning lab'].includes(page)&&<NewsForecast d={d} compact={page==='Overview'}/>}
 {page==='Stock research'&&<Research d={d}/>}
 {page==='Markets'&&<><Directory data={data} d={d}/><Market data={data}/></>}
 {page==='Predictions'&&<><Ranks d={d}/><ForwardHistory/></>}
 {page==='News'&&<NewsDesk data={data} d={d}/>}
 {page==='AI Assistant'&&<><Assistant data={data} d={d}/></>}
 {page==='Mutual funds'&&<><NavFinder/><FundDesk view={d?.session}/></>}
 {page==='Learning lab'&&<><Evidence43 d={d}/><Calibration d={d}/><Coverage d={d}/><EventPanel d={d}/><Audit d={d}/><Quality view={d?.session}/><ForwardHistory/><Mistakes d={d}/><Ranks d={d}/></>}
 {page==='Portfolio'&&<Portfolio48 d={d} data={data}/>}
 {page==='Learning lab'&&<Learning48 d={d}/>}
 {page==='Optimization'&&<Optimization/>}
 {page==='System'&&<article><h2>Snapshot health</h2><Evidence43 d={d} system/><Coverage d={d}/><p>Intraday · {d?.session?.at||'Waiting'} · {d?.session?.rows?.length||0} tracked · {d?.session?.indices?.length||0}/5 indices</p><p>Daily · {d?.today_count||0} scored · {d?.today_unavailable||0} unavailable · {data?.catalogue?.length||0} listed</p><h2>Daily batch history · UTC</h2><p>Last batch · {s?.jobs?.find(j=>j.name==='scheduled_run')?.finished||'Waiting for first snapshot'}</p>{s?.jobs?.map(j=><div className="headline" key={j.id}><b>{j.name} · {j.status}</b><p>{j.detail}</p><small>{j.finished}</small></div>)}</article>}
 <footer>FinPulse AI Pro · Experimental research · Scheduled snapshots · On-demand changes are temporary</footer></main></div>
}
function Market({data}){const [query,Q]=useState(''),[symbol,S]=useState(''),[watch,W]=useState(()=>{try{return JSON.parse(localStorage.getItem('fp-watch')||'[]')}catch{return []}}),[only,O]=useState(false);const prices=data?.prices||[];const selected=prices.find(p=>p.symbol===symbol&&p.symbol.toLowerCase().includes(query.toLowerCase())&&(!only||watch.includes(p.symbol)))?.symbol||prices.find(p=>p.symbol.toLowerCase().includes(query.toLowerCase())&&(!only||watch.includes(p.symbol)))?.symbol||'';const [history,error]=useFeed('/api/data/history?symbol='+encodeURIComponent(selected));const rows=history?.symbol===selected?history.rows:[];const vals=rows.map(r=>r.close);const lo=Math.min(...vals),hi=Math.max(...vals);const points=vals.map((v,i)=>`${20+i*660/Math.max(1,vals.length-1)},${180-(v-lo)*150/Math.max(hi-lo,0.001)}`).join(' ');function toggle(x){const next=watch.includes(x)?watch.filter(v=>v!==x):[...watch,x];W(next);localStorage.setItem('fp-watch',JSON.stringify(next))}return <><article><h2>Saved price history</h2><p>Delayed daily closes, not live quotes. Current session may be incomplete.</p><div className="tools"><input placeholder="Filter saved charts" value={query} onChange={e=>Q(e.target.value)}/><button onClick={()=>O(!only)}>{only?'Show all':'Watchlist only'}</button></div><div className="scroll"><table><thead><tr><th>Symbol</th><th>Close</th><th>Session</th><th>Watchlist</th></tr></thead><tbody>{prices.filter(p=>p.symbol.toLowerCase().includes(query.toLowerCase())&&(!only||watch.includes(p.symbol))).map(p=><tr key={p.symbol}><td><button onClick={()=>S(p.symbol)}>{p.symbol}</button></td><td>₹{p.close.toFixed(2)}</td><td>{p.session}</td><td><button aria-label={'Toggle watchlist '+p.symbol} onClick={()=>toggle(p.symbol)}>{watch.includes(p.symbol)?'★':'☆'}</button></td></tr>)}</tbody></table></div>{!prices.length&&<p>Waiting for collected prices.</p>}</article><article><h2>{selected||'Stock'} · historical close</h2>{error&&<p role="alert">Chart unavailable: {error}</p>}{rows.length>1?<><svg className="chart" viewBox="0 0 700 210" role="img" aria-label="Historical daily closing prices"><path d="M20 30H680 M20 105H680 M20 180H680" stroke="currentColor" opacity=".15"/><polyline points={points} fill="none" stroke="var(--accent)" strokeWidth="3" vectorEffect="non-scaling-stroke"/></svg><div className="tools"><span>{rows[0].session} · ₹{vals[0].toFixed(2)}</span><span>{rows.at(-1).session} · ₹{vals.at(-1).toFixed(2)}</span></div></>:<p>Not enough historical bars.</p>}</article></>}
function Optimization(){const [results,error]=useFeed('/api/models/optimization');const rows=results||[];return <article><h2>Model optimization laboratory</h2><p>Research only. No automatic production promotion.</p>{error&&<p>{error}</p>}{!rows.length&&<p>Waiting for sufficient historical data and optimization run.</p>}{rows.filter((r,i)=>rows.findIndex(x=>x.symbol===r.symbol)===i).map(r=><p key={r.version}>{r.symbol} · baseline Brier {r.baseline?.brier?.toFixed(4)} · challenger Brier {r.challenger?.brier?.toFixed(4)} · {r.test_rows} test rows · {r.trials} trials · {r.improved_on_research_split?'Lower research Brier':'No improvement'} · {r.created}</p>)}</article>}

function Funds(){const [rows,R]=useState([]),[error,E]=useState(''),[kind,K]=useState('sip'),[amount,A]=useState('5000'),[rate,V]=useState('8'),[months,M]=useState('120'),[initial,I]=useState('500000'),[result,S]=useState(null);const base=BASE;const [feed,feedError]=useFeed('/api/funds/compare',60000);useEffect(()=>{if(feed)R(feed);E(feedError)},[feed,feedError]);const pct=x=>x==null?'—':(100*x).toFixed(2)+'%';async function calc(e){e.preventDefault();S(null);try{const r=await request(base+'/api/funds/calculator?'+new URLSearchParams({kind,amount,annual_rate:rate,months,initial}));if(!r.ok)throw Error('Check calculator inputs');S(await r.json());E('')}catch(e){E(e.message)}}return <article><h2>Mutual fund research</h2><FundSearch onAdded={()=>Promise.allSettled([...feeds].map(f=>f()))}/><p>Historical NAV metrics, not forecasts. Sharpe and Sortino use zero risk-free rate and monthly returns.</p>{error&&<p role="alert">{error}</p>}{!rows.length&&<p>Waiting for NAV collection.</p>}<div style={{overflowX:'auto'}}><table><thead><tr>{['Fund','NAV / date','1Y CAGR','3Y CAGR','5Y CAGR','Volatility','Drawdown','Sharpe','Sortino','Rolling 1Y median'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{rows.map(x=><tr key={x.scheme}><td>{x.name} ({x.scheme})</td><td>₹{x.latest_nav} / {x.as_of}</td>{[x.returns?.['1'],x.returns?.['3'],x.returns?.['5'],x.volatility,x.max_drawdown].map((v,i)=><td key={i}>{pct(v)}</td>)}<td>{x.sharpe?.toFixed(2)??'—'}</td><td>{x.sortino?.toFixed(2)??'—'}</td><td>{pct(x.rolling_1y?.median)}</td></tr>)}</tbody></table></div><h3>Investment scenario calculator</h3><form onSubmit={calc}><label>Type <select value={kind} onChange={e=>{K(e.target.value);S(null)}}><option value="sip">SIP</option><option value="lumpsum">Lumpsum</option><option value="swp">SWP</option></select></label><label> Amount ₹ <input type="number" min="1" value={amount} onChange={e=>A(e.target.value)} required/></label>{kind==='swp'&&<label> Initial balance ₹ <input type="number" min="0" value={initial} onChange={e=>I(e.target.value)} required/></label>}<label> Annual return % <input type="number" min="-99" max="100" step="any" value={rate} onChange={e=>V(e.target.value)} required/></label><label> Months <input type="number" min="1" max="600" value={months} onChange={e=>M(e.target.value)} required/></label><button>Calculate</button></form>{result&&<p>Scenario balance: ₹{result.final_balance.toLocaleString('en-IN')} · Withdrawn: ₹{result.withdrawn.toLocaleString('en-IN')} · {result.assumption}</p>}</article>}

function BroadMarket(){const [q,Q]=useState(''),[symbol,S]=useState(''),[result,R]=useState(null),[busy,B]=useState(false),[err,E]=useState('');const [rank,re]=useFeed('/api/market/rankings');const [matches,me]=useFeed('/api/market/search?q='+encodeURIComponent(q));async function run(){B(true);E('');R(null);try{let t=symbol.trim().toUpperCase();if(!t.endsWith('.NS')&&!t.endsWith('.BO'))t+='.NS';const r=await request(BASE+'/api/market/analyze?symbol='+encodeURIComponent(t));if(!r.ok)throw Error('Analysis unavailable');R(await r.json())}catch(e){E(e.message)}finally{B(false)}}return <article><h2>Full market research scanner</h2><p>Experimental next-session direction estimates, not validated signals. Up/down means movement beyond ±0.5%; otherwise sideways. Rankings require historical baseline improvement and at least 70% estimated probability; not live validated.</p><p>Coverage: {rank?.scored??0} scored / {rank?.total??0} catalogued · anchor {rank?.anchor??'pending'}</p>{re&&<p>{re}</p>}<section className="metrics">{[['Strong upward candidates',rank?.up,false],['Strong downward candidates',rank?.down,true]].map(([title,rows,down])=><article key={title}><h3>{title}</h3>{rows?.map(r=><p key={r.symbol}>{r.symbol} · {((down?r.p_down:r.p_up)*100).toFixed(1)}% · ₹{r.close.toFixed(2)}</p>)}{!rows?.length&&<p>No reliable candidate meets research filters yet.</p>}</article>)}</section><h3>Experimental watchlist — not validated signals</h3><p>Relative probability rankings among scanned stocks only; even the highest may be weak or not the most likely direction.</p><section className="metrics">{[["Top 5 upward research estimates",rank?.experimental_up,"p_up"],["Top 5 downward research estimates",rank?.experimental_down,"p_down"]].map(([title,rows,k])=><article key={title}><h3>{title}</h3>{rows?.map(r=><p key={r.symbol}><button onClick={()=>S(r.symbol)}>{r.symbol}</button> · {(100*r[k]).toFixed(1)}% · {r.eligible?"Historical filter passed":"Weak evidence"}</p>)}{!rows?.length&&<p>No directional estimates yet.</p>}</article>)}</section><h3>Search company or ticker</h3><input value={q} onChange={e=>Q(e.target.value)} placeholder="Company name"/>{me&&<p>{me}</p>}<div className="scroll" style={{maxHeight:180}}>{matches?.map(m=><p key={m.symbol}><button onClick={()=>S(m.symbol)}>{m.symbol} — {m.name}</button></p>)}</div><div className="tools"><input value={symbol} onChange={e=>S(e.target.value)} placeholder="Ticker e.g. SBIN.NS"/><button disabled={busy||!symbol.trim()} onClick={run}>{busy?'Analysing…':'Analyse stock'}</button></div>{err&&<p>{err}</p>}{result&&<p>{result.status||`${result.symbol}: upward ${(result.p_up*100).toFixed(1)}%, downward ${(result.p_down*100).toFixed(1)}%, sideways ${(result.p_side*100).toFixed(1)}%, anchor ${result.anchor}, test rows ${result.test_rows}, log loss ${result.log_loss.toFixed(3)}, ${result.eligible ? "historical filter passed; not live validated" : "insufficient evidence"}`}</p>}</article>}

function FundSearch({onAdded}){const [q,Q]=useState(''),[rows,R]=useState([]),[msg,M]=useState(''),[busy,B]=useState(false);async function search(){B(true);M('Searching…');try{const r=await request(BASE+'/api/funds/search?q='+encodeURIComponent(q));if(!r.ok)throw Error('Fund catalogue unavailable');R(await r.json());M('Select a scheme to load NAV history.')}catch(e){M(e.message)}finally{B(false)}}async function add(code){B(true);M('Loading NAV history…');try{const r=await request(BASE+'/api/funds/load?scheme='+encodeURIComponent(code),{method:'POST'});if(!r.ok)throw Error('NAV collection failed');onAdded()}catch(e){M(e.message)}finally{B(false)}}return <section><div className="tools"><input value={q} onChange={e=>Q(e.target.value)} placeholder="Search mutual fund name"/><button disabled={busy||q.trim().length<2} onClick={search}>Search funds</button></div><p role="status">{msg}</p><div className="scroll" style={{maxHeight:220}}>{rows.map(x=><p key={x.schemeCode}><button disabled={busy} onClick={()=>add(x.schemeCode)}>{x.schemeName}</button></p>)}</div></section>}

function StockAssistant(){
 const [q,Q]=useState(''),[symbol,S]=useState(''),[matches,M]=useState([]),[result,R]=useState(null),[busy,B]=useState(false),[error,E]=useState('');
 useEffect(()=>{let active=true;M([]);if(q.trim().length<2)return;const timer=setTimeout(async()=>{try{const r=await request(BASE+'/api/market/search?q='+encodeURIComponent(q.trim()));if(!r.ok)throw Error('Search unavailable');const v=await r.json();if(active)M(v)}catch(e){if(active)E(e.message)}},300);return()=>{active=false;clearTimeout(timer)}},[q]);
 async function run(t){B(true);E('');R(null);try{const r=await request(BASE+'/api/market/assistant?symbol='+encodeURIComponent(t),{timeout:120000});if(!r.ok)throw Error('Research unavailable (HTTP '+r.status+')');R(await r.json())}catch(e){E(e.message)}finally{B(false)}}
 return <article><h2>AI Stock Research Assistant</h2><p>Search a company, select its ticker and review. Missing model evidence is generated automatically. Research only, not a purchase recommendation.</p><input disabled={busy} value={q} onChange={e=>{Q(e.target.value);S('');R(null);E('')}} placeholder="Company name e.g. Physicswallah"/><div className="scroll" style={{maxHeight:220}}>{matches.map(m=><p key={m.symbol}><button disabled={busy} onClick={()=>{S(m.symbol);R(null)}}>{m.name} — {m.symbol}</button></p>)}</div><div className="tools"><input disabled={busy} value={symbol} onChange={e=>S(e.target.value.toUpperCase())} placeholder="Exact ticker e.g. PWL.NS"/><button disabled={busy||!symbol.trim()} onClick={()=>run(symbol.trim())}>{busy?'Fetching data and reviewing…':'Review stock'}</button></div>{busy&&<p role="status">Fetching historical prices and training if needed. This can take up to two minutes.</p>}{error&&<p role="alert">{error}</p>}{result&&<><h3>{result.status||result.assessment}</h3><p>{result.symbol} {result.anchor}</p><p>{result.summary}</p><p>{result.ai_explanation}</p><p>{result.limitations}</p><small>{result.provider}</small></>}</article>
}

function LiveResearch(){const [q,Q]=useState(''),[symbol,S]=useState(''),[result,R]=useState(null),[busy,B]=useState(false),[error,E]=useState('');const [matches]=useFeed(q.trim().length>=2?'/api/market/search?q='+encodeURIComponent(q):null);
useEffect(()=>{if(!result||busy||result.symbol!==symbol)return;feeds.add(load);return()=>{feeds.delete(load)}},[result,busy,symbol])
async function load(){B(true);E('');try{const r=await request(BASE+'/api/research/company?symbol='+encodeURIComponent(symbol),{timeout:45000});if(!r.ok)throw Error('HTTP '+r.status);R(await r.json());return true}catch(e){E(e.message);return false}finally{B(false)}}return <article><h2>Latest price and company news</h2><p>Delayed five-minute bars, not exchange live quotes. Headlines are not verified price forecasts.</p><input value={q} onChange={e=>{Q(e.target.value);S('');R(null)}} placeholder="Company name"/>{q.trim().length>=2&&<div className="scroll" style={{maxHeight:160}}>{matches?.map(m=><p key={m.symbol}><button onClick={()=>{S(m.symbol);R(null)}}>{m.name} · {m.symbol}</button></p>)}</div>}<div className="tools"><input value={symbol} onChange={e=>{S(e.target.value.toUpperCase());R(null)}} placeholder="SBIN.NS"/><button disabled={busy||!symbol} onClick={load}>{busy?'Fetching…':'Fetch latest news and price'}</button></div>{error&&<p role="alert">{error}</p>}{result&&<><h3>{result.name}</h3>{result.quote?<p>₹{result.quote.price.toFixed(2)} · bar time {result.quote.as_of} · change from prior available session {result.quote.change_pct?.toFixed(2)??'N/A'}%</p>:<p>Price unavailable: {result.errors.quote}</p>}<p>Retrieved {result.retrieved} · cached up to five minutes</p>{result.errors.news&&<p role="alert">News unavailable: {result.errors.news}</p>}{result.news.map((n,i)=><p key={i}><a href={n.url} target="_blank" rel="noopener noreferrer">{n.title}</a> · {n.source} · {n.published} · {n.impact||"Unclassified"}</p>)}{!result.news.length&&<p>No matching recent headlines returned.</p>}<p>News impact prediction not validated; no automatic buy/sell signal.</p></>}</article>}

const pct=v=>v==null?'Not measured':(100*v).toFixed(1)+'%';
function ForwardHistory(){
 const [query,Q]=useState(''),[offset,O]=useState(0);
 const [d,e]=useFeed('/api/learning/adaptive?limit=50&offset='+offset+'&q='+encodeURIComponent(query),15000);
 const [legacy,le]=useFeed('/api/predictions/forward',60000);
 const l=d?.learning;
 return <><article><h2>Continuous learning lab</h2>
 {e&&<p role="alert">{e}</p>}
 <section className="metrics">{[['Forecasts',d?.total],['Unique companies',d?.unique],['Verified',d?.verified],['Pending',d?.pending],['Measured accuracy',pct(d?.accuracy)],['Excluded outcomes',d?.excluded]].map(([k,v])=><article key={k}><small>{k}</small><h2>{v??'—'}</h2></article>)}</section>
 <h3>Automatic model learning</h3><p>{!l?'Loading…':!l.enabled?'Learning disabled in .env':l.active?'Adaptive challenger active for experimental forecasts':l.ready?'Challenger training and shadow predictions; price baseline still published':'Collecting verified examples before first adaptive training'}</p>
 <p>Verified training window · Last 30 resolved sessions · Missing classes {['up','side','down'].filter(x=>!l?.classes?.includes(x)).join(', ')||'none'}</p>
 <p>Training examples: {l?.training_rows??'—'} · Companies: {l?.training_symbols??'—'} · Sessions: {l?.training_sessions??'—'} · Required before training: {l?.min_train??60} verified examples across {l?.min_train_sessions??3} sessions and all three direction classes.</p>
 <p>Lower average error on {l?.session_wins??0} of {l?.shadow_sessions??0} comparison sessions. Activation requires wins on at least half the dates and lower average daily log loss.</p>
 <p>Shadow comparison: {l?.challenger?.rows??0}/{l?.min_shadow??100} paired outcomes · {l?.shadow_sessions??0}/{l?.min_shadow_sessions??10} sessions. The challenger must improve log loss by 2% and not reduce overall or balanced directional accuracy before experimental deployment.</p>
 <div className="scroll"><table><thead><tr><th>Forward model</th><th>Paired accuracy</th><th>Balanced accuracy</th><th>Log loss (lower is better)</th></tr></thead><tbody><tr><td>Price baseline</td><td>{pct(l?.price?.accuracy)}</td><td>{pct(l?.price?.balanced_accuracy)}</td><td>{l?.price?.log_loss?.toFixed(4)??'—'}</td></tr><tr><td>Price + news adaptive</td><td>{pct(l?.challenger?.accuracy)}</td><td>{pct(l?.challenger?.balanced_accuracy)}</td><td>{l?.challenger?.log_loss?.toFixed(4)??'—'}</td></tr></tbody></table></div>
 <h3>Accuracy by direction</h3><div className="scroll"><table><thead><tr><th>Direction</th><th>Verified predictions</th><th>Correct</th><th>Precision</th><th>Recall</th></tr></thead><tbody>{['up','down','side'].map(k=><tr key={k}><td>{k}</td><td>{d?.by_direction?.[k]?.predictions??'—'}</td><td>{d?.by_direction?.[k]?.correct??'—'}</td><td>{pct(d?.by_direction?.[k]?.precision)}</td><td>{pct(d?.by_direction?.[k]?.recall)}</td></tr>)}</tbody></table></div><p>Last verified: {l?.last_verified||'None'}. The forecast snapshots are immutable; only actual completed outcomes enter training. No guaranteed improvement.</p>
 </article><article><h2>Forecast ledger · latest 5,000</h2><p>Weekday batch · {d?.research?.run?.limit||"configured"} stock attempt limit per weekday. Rotating market catalogue; daily close forecast and subsequent observed close verification.</p>
 <div className="tools"><input placeholder="Filter ticker or anchor date" value={query} onChange={ev=>{Q(ev.target.value);O(0)}}/><button onClick={()=>O(Math.max(0,offset-50))} disabled={!offset}>Previous</button><button onClick={()=>O(offset+50)} disabled={!d||offset+50>=d.matching}>Next</button><span>{d?.matching??0} matching forecasts</span></div>
 <div className="scroll"><table><thead><tr>{['Stock / anchor','Forecast','Close','News','Model','Actual result'].map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>{d?.rows?.map(r=><tr key={r.symbol+r.anchor}><td>{r.symbol}<br/>{r.anchor}</td><td>{r.direction} · {pct(r.probs[r.direction])}</td><td>₹{r.close.toFixed(2)}</td><td>{r.news_count} matches ({r.news_counts.positive}+ / {r.news_counts.negative}−){!r.news_available?' · feed stale/unavailable':''}</td><td>{r.model}</td><td>{r.reason?'Excluded: '+r.reason:r.correct==null?'Pending':(r.correct?'Correct':'Incorrect')+' · '+r.actual_direction+' · '+r.actual_session}</td></tr>)}</tbody></table></div>
 {!d?.rows?.length&&<p>No new forecasts yet; background writer runs after 16:00 IST on weekdays.</p>}</article>
 </>
}
function Intelligence(){const [items,e]=useFeed('/api/ai/explanations'),[m,err]=useFeed('/api/models/performance');const a=items||[];return <article><h2>AI intelligence</h2>{(e||err)&&<p>{e||err}</p>}<p>Unverified headline explanations, not investment advice.</p>{a.map(x=><p key={x.url}>{x.title} — {x.explanation} ({x.provider})</p>)}{!a.length&&<p>No AI explanations yet.</p>}<h2>Experimental historical evaluation</h2><p>{m?.status}</p>{m?.results.map(x=><p key={x.symbol+x.model}>{x.symbol} · {x.model} · accuracy {(100*x.accuracy).toFixed(1)}% · baseline {(100*x.baseline).toFixed(1)}% · {x.test_rows} test rows</p>)}</article>}
createRoot(document.getElementById('root')).render(<App/>)
