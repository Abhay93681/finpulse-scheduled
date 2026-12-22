import React,{useState,useEffect,useRef,useMemo} from 'react'
import {Newspaper,Search,ExternalLink,Clock3} from 'lucide-react'
import EventPanel from './EventPanel'
import {signal} from './Desk'
import './news33.css'

const fmt=t=>new Date(t).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})+' IST'
const norm=t=>String(t||'').trim().toLowerCase().replace(/\.ns$/,'').replace(/[^a-z0-9]+/g,' ').trim()
const short=n=>String(n||'').replace(/\s+(limited|ltd\.?)$/i,'')
const pct=p=>p==null?'—':(100*p).toFixed(1)+'%'
const age=(n,now)=>(now-Date.parse(n.published))/3600000
const fingerprint=t=>norm(t.replace(/ - [^-]+$/,''))
const safe=url=>{try{return new URL(url).protocol==='https:'}catch{return false}}
const aliases={BEL:['Bharat Electronics'],SBIN:['SBI'],TCS:['Tata Consultancy Services'],INFY:['Infosys'],RELIANCE:['Reliance Industries'],BHARTIARTL:['Airtel']}
const noise=/\b(NBA|Milwaukee Bucks|Gary Trent|Trent Alexander|Trent Bridge|Nottingham Trent|Trent University|Trent Boult|Premier League|IPL auction|cricket score|Siemens AG CDR)\b|SMNS\/CAD|stock price (&|and) chart|share price (today|[-:]?\s*live)|live share price|stock price today|rrb ntpc|admit card|stock screener|stock price chart/i
function fits38(id,title){
 if(id==='TCS'&&/\b(?:Tecsys|Container Store|TCS\s*:\s*(?:CA|US)|TCS\.(?:TO|L)|(?:TSX|TSXV|NYSE|NASDAQ|LSE)\s*:\s*TCS)\b/i.test(title))return false
 if(id==='BANKINDIA'&&!/\b(bank of india|bankindia)\b/i.test(title.replace(/\bstate bank of india\b/gi,'')))return false
 const t=title.split(' - ')[0]
 if(id==='BEL')return /\bBharat Electronics\b|\bBEL (?:shares?|stock|profit|Q[1-4]|wins|secures|bags|receives|gets|orders?|results|earnings)\b|\bNSE:? *BEL\b/i.test(t)&&!/\bBEL (?:Fuse|Group|Canada)\b/i.test(t)
 if(id==='TRENT')return /\b(Trent (Ltd|Limited|shares?|stock|profit|results|Q[1-4])|Westside|Zudio|Tata Group|NSE:? *Trent)\b/i.test(t)&&/shares?|stocks?|BSE|NSE|profit|dividend|revenue|earnings|results|quarter|Q[1-4]|guidance|margin|EBITDA|PAT|contract|board|stake|SEBI|crore|₹/i.test(t)
 if(id==='TCS'&&/tax collected at source|TDS|LRS|foreign remittance|income tax/i.test(t)&&!/Tata Consultancy/i.test(t))return false
 if(id==='SBIN'&&/\bSBI (mutual fund|life|mf|card|securities|general|funds|ETF)/i.test(t)&&!/State Bank of India/i.test(t))return false
 if(id==='IDEA')return /Vodafone Idea/i.test(t)
 if(id==='OIL')return /Oil India/i.test(t)
 if(id==='BSE')return /BSE (Ltd|Limited|shares?|stock|profit|results)/i.test(t)
 return true
}
function tone(t){
 if(/\b(?:profit|revenue|earnings|pat) (?:rises|jumps|grows|surges|climbs|increases)\b.*\b(?:cuts?|lowers?|slashes?|reduces?) (?:eps|guidance|outlook|estimates?)\b/i.test(t))return 'uncertain'
 if(/\b(?:cancelled|terminated|rejected|proposed|seeks|plans to|in talks|subject to|denial|unconfirmed)\b/i.test(t)&&/\b(?:signs|signed|bags|wins|secures)\b/i.test(t))return 'uncertain'
 if(/\b(not|denied|denies|likely|could|rumou?r|might|forecast|may|expected)\b/i.test(t))return 'uncertain'
 const pos=/(profit|earnings|revenue) (jumps|rises|climbs|surges|grows)|\b(wins|secures|bags|signs|signed) .{0,40}(order|contract)|raises guidance|credit upgrade/i.test(t)
 const neg=/(profit|earnings|revenue) (falls|drops|slumps|declines)|net loss|cuts guidance|regulatory penalty|loses contract|credit downgrade/i.test(t)
 return pos===neg?'uncertain':pos?'positive':'negative'
}
function queryFor(stock){
 const company=short(stock.name).replace(/[^a-z0-9 &.-]/gi,' ').trim()
 return [...new Set([company,...(aliases[stock.id]||[]),stock.id.length>=3?stock.id:''].filter(Boolean))]
}
function fromWeb(raw,stock,companies){
 const others=companies.filter(c=>c.id!==stock.id).map(c=>[c.id,[...new Set([short(c.name),c.id,...(aliases[c.id]||[])].map(norm).filter(n=>n.length>=4||['sbi','tcs','itc','bel'].includes(n)))]]).filter(x=>x[1].length)
 const terms=queryFor(stock).map(norm)
 if(!Array.isArray(raw.articles))throw Error('No feed')
 return raw.articles.flatMap(a=>{
  const title=String(a.title||''),text=' '+norm(title)+' '
  if(!safe(a.url)||noise.test(title)||!terms.some(s=>s&&text.includes(' '+s+' ')))return []
  if(!fits38(stock.id,title))return []
  if(stock.id==='SBIN'&&/\bSBI (mutual fund|life|mf|card|securities)/i.test(title))return []
  if(stock.id==='ITC'&&/input tax credit|ITC hotels/i.test(title))return []
  const published=String(a.seendate||'').replace(/^(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)Z$/,'$1-$2-$3T$4:$5:$6Z')
  if(!Number.isFinite(Date.parse(published)))return []
  const symbols=[stock.id]
  for(const [id,names] of others)if(fits38(id,title)&&names.some(n=>text.includes(' '+n+' ')))symbols.push(id)
  if(['TMPV','TMCV'].includes(stock.id)&&text.includes(' tata motors ')&&!text.includes(' '+norm(stock.id)+' ')){
   const sibling=stock.id==='TMPV'?'TMCV':'TMPV'
   if(!symbols.includes(sibling))symbols.push(sibling)
  }
  return [{title,url:a.url,published,tone:tone(title),method:'GDELT · headline rules',web:true,symbols}]
 })
}
function assessment(rows,now){
 let positive=0,negative=0,used=0
 for(const r of rows){
  if(age(r,now)>48||r.symbols?.length!==1||!['positive','negative'].includes(r.tone))continue
  used++
  const weight=2**(-age(r,now)/12)
  if(r.tone==='positive')positive+=weight
  else negative+=weight
 }
 const net=positive-negative
 const side=Math.abs(net)<.35||Math.abs(net)<.4*(positive+negative)?'unclear':net>0?'positive':'negative'
 return {side,used}
}
export default function NewsDesk({data,d}){
 const [symbol,S]=useState(''),[query,Q]=useState(''),[keyword,K]=useState(''),[filter,F]=useState('all'),[hours,H]=useState(72)
 const [limit,L]=useState(15),[extra,E]=useState([]),[message,M]=useState(''),[busy,B]=useState(false),[now,T]=useState(Date.now)
 const request=useRef(null),last=useRef(0)
 useEffect(()=>{const id=setInterval(()=>T(Date.now()),10000);return()=>{clearInterval(id);request.current?.abort()}},[])
 const companies=useMemo(()=>{
  const table=new Map()
  for(const r of (data?.catalogue?.length?data.catalogue:d?.session?.rows||[])){
   const id=r.symbol.replace(/\.NS$/,'')
   table.set(id,{id,name:r.name||id})
  }
  return [...table.values()]
 },[data,d])
 const input=norm(query)
 const results=input?companies.filter(x=>norm(x.id+' '+x.name+' '+(aliases[x.id]||[]).join(' ')).includes(input)).sort((a,b)=>Number(norm(b.id)===input)-Number(norm(a.id)===input)):[]
 const stock=companies.find(x=>x.id===symbol)||results.find(x=>norm(x.id)===input)||(results.length===1?results[0]:null)
 function reset(next,id=''){
  request.current?.abort();request.current=null;B(false);S(id);Q(next);E([]);M('');K('');F('all');H(72);L(15)
 }
 const [pulse,setPulse]=useState(null),[delayed,setDelayed]=useState(false)
 const pending=useRef(null)
 async function refreshPulse(){
  if(pending.current)return pending.current
  pending.current=(async()=>{
   try{
    const res=await fetch('./pulse37.json',{cache:'no-store',signal:AbortSignal.timeout(8500)})
    if(!res.ok)throw Error()
    const pack=await res.json()
    if(!Array.isArray(pack.news)||!Number.isFinite(Date.parse(pack.at)))throw Error()
    setPulse(pack);setDelayed(false);T(Date.now())
   }catch{setDelayed(true)}
   finally{pending.current=null}
  })()
  return pending.current
 }
 useEffect(()=>{
  refreshPulse()
  const id=setInterval(()=>{if(!document.hidden)refreshPulse()},180000)
  return()=>clearInterval(id)
 },[])
 const freshRows=useMemo(()=>{
  if(!pulse)return []
  const rows=pulse.news.filter(r=>r&&typeof r.title==='string'&&safe(r.url)&&Number.isFinite(Date.parse(r.published)))
  if(!stock)return rows.map(r=>({...r,symbols:[],method:r.source,tone:tone(r.title)}))
  const raw={articles:rows.map(r=>({...r,seendate:r.published}))}
  const methods=new Map(rows.map(r=>[r.url,r.source]))
  return fromWeb(raw,stock,companies).map(r=>({...r,method:methods.get(r.url)+' · headline rules'}))
 },[pulse,stock,companies])
 async function latest(){
  if(!stock||busy)return
  if(Date.now()-last.current<6000){M('Wait a few seconds before the next request.');return}
  last.current=Date.now()
  const control=new AbortController();request.current=control
  B(true);M('Checking web and saved feeds…')
  refreshPulse()
  let issue='No matching GDELT articles'
  const timer=setTimeout(()=>control.abort(),8000)
  try{
   const terms=queryFor(stock).filter(x=>x.length>=4).map(x=>'"'+x.replace(/"/g,'')+'"')
   if(!terms.length)throw Error('Company name too short')
   const q=terms.length>1?'('+terms.join(' OR ')+')':terms[0]
   const params=new URLSearchParams({query:q+' sourcelang:english',mode:'artlist',format:'json',timespan:'1d',sort:'datedesc',maxrecords:'25'})
   const res=await fetch('https://api.gdeltproject.org/api/v2/doc/doc?'+params,{signal:control.signal,credentials:'omit',referrerPolicy:'no-referrer'})
   if(!res.ok)throw Error('HTTP '+res.status)
   const at=Date.now(),rows=fromWeb(await res.json(),stock,companies).filter(n=>age(n,at)>=0&&age(n,at)<=72)
   if(request.current!==control)return
   if(rows.length){B(false);T(at);E(prev=>[...rows,...prev].slice(0,200));M('GDELT checked · '+fmt(at));return}
  }catch(err){
   issue='GDELT · '+(control.signal.aborted?'8s timeout':err instanceof TypeError?'Network or browser access error':err instanceof SyntaxError?'Invalid JSON':err.message)
  }finally{clearTimeout(timer);}
  if(request.current!==control)return
  try{
   const res=await fetch('./rss34.json',{cache:'no-store',signal:AbortSignal.timeout(8000)})
   if(!res.ok)throw Error()
   const backup=await res.json()
   if(request.current!==control)return
   const items=backup.news.filter(r=>r.symbols.includes(stock.id)&&age(r,Date.now())>=0&&age(r,Date.now())<=72)
   E(prev=>[...items,...prev].slice(0,200));T(Date.now())
   M(issue+' · RSS checked '+fmt(backup.at)+' · '+items.length+' matches before merging')
  }catch{if(request.current===control)M(issue+' · RSS check failed. Showing available headlines.')}
  finally{if(request.current===control)B(false)}
 }
 const articles=useMemo(()=>{
  const all=new Map()
  for(const r of [...(data?.news||[]),...freshRows,...extra]){
   if(!safe(r.url)||noise.test(r.title)||!(age(r,now)>=0&&age(r,now)<=72))continue
   if(stock&&(!r.symbols?.includes(stock.id)||!fits38(stock.id,r.title)))continue
   const key=fingerprint(r.title)
   if(key&&!all.has(key))all.set(key,r)
  }
  return [...all.values()].sort((a,b)=>Date.parse(b.published)-Date.parse(a.published))
 },[data,stock,extra,now,freshRows])
 const shown=query&&!stock?[]:articles.filter(r=>age(r,now)<=hours&&(filter==='all'||filter===r.tone)&&norm(r.title).includes(norm(keyword)))
 const daily=d?.research?.stocks?.find(x=>x.symbol===stock?.id+'.NS'),anchor=d?.research?.anchor
 const intra=d?.session?.rows?.find(r=>r.symbol===stock?.id)?.forecast
 const fresh=intra&&Date.parse(intra.asof)<=now&&Date.parse(intra.expires)>now
 const nextClose=new Date(anchor+'T15:30:00+05:30')
 nextClose.setUTCDate(nextClose.getUTCDate()+1)
 if(nextClose.getUTCDay()===6)nextClose.setUTCDate(nextClose.getUTCDate()+2)
 if(nextClose.getUTCDay()===0)nextClose.setUTCDate(nextClose.getUTCDate()+1)
 const active=daily?.pending&&now>=Date.parse(daily.created)&&now<nextClose.getTime()
 const p=fresh?intra.probs:active?daily.horizons[1]:null
 const {side,used}=assessment(articles,now),sign=signal(p)
 const conflict=sign==='UP'&&side==='negative'||sign==='DOWN'&&side==='positive'
 const report=data?.comparison,bin=report?.model?.[side]
 const label=conflict?'Mixed · no signal':sign==='No signal'||side==='unclear'?'No clear direction':sign==='UP'?'Upward lean':'Downward lean'
 const source=stock?'https://news.google.com/search?q='+encodeURIComponent('"'+short(stock.name)+'" shares when:3d')+'&hl=en-IN&gl=IN&ceid=IN:en':''
 return <div className="news33">
 <article className="brief"><div className="between"><h2><Newspaper size={18}/> Stock news</h2><small>Scheduled RSS · {data?.rssCount??'—'} matches before merging · Saved · {data?.asof?fmt(data.asof):'Waiting for update'}</small></div>
 <p>{pulse?<>{now-Date.parse(pulse.at)>5400000?'Older news snapshot':'News snapshot'} · {fmt(pulse.at)} · {freshRows.length} matches before merging</>:'News snapshot pending'}{delayed?' · Update unavailable, using saved sources':''}</p>
 {pulse&&Number.isFinite(pulse.received)&&<p>Latest check · {pulse.received} retrieved, {pulse.retained} retained from earlier feeds. Article dates stay unchanged.</p>}
 {pulse&&<details><summary>News source status</summary>{Object.entries(pulse.status||{}).map(([k,v])=><div key={k}>{k} · {String(v)}</div>)}</details>}
 <div className="newsform">
 <label>Company or NSE ticker<input aria-label="News stock" placeholder="SBIN, Infosys, Tata Motors…" value={query} onChange={e=>reset(e.target.value)}/></label>
 <label>Headline keyword<input aria-label="Headline keyword" placeholder="Profit, order, RBI…" value={keyword} onChange={e=>{K(e.target.value);L(15)}}/></label>
 <button onClick={()=>reset('')}>Clear</button></div>
 {input&&!symbol&&<div className="tools">{results.slice(0,8).map(x=><button key={x.id} onClick={()=>reset(x.id,x.id)}>{x.id} · {x.name}</button>)}{!results.length&&<p>No matching company. Try a ticker or use the keyword field.</p>}{results.length>1&&!stock&&<p>Select one company to see its outlook.</p>}</div>}
 {!input&&<div className="tools">{['SBIN','TCS','RELIANCE','INFY','NTPC'].filter(id=>companies.some(r=>r.id===id)).map(id=><button key={id} onClick={()=>reset(id,id)}>{id}</button>)}</div>}
 {stock&&<><div className="between"><strong>{stock.name} · {stock.id}</strong><div className="tools"><button disabled={busy} className="findnews" onClick={latest}><Search size={16}/>{busy?'Checking…':'Find latest'}</button><a href={source} target="_blank" rel="noreferrer">Google News ↗</a></div></div>
 <small>Find latest sends the company query to GDELT. Web matches stay in this tab. The time shown is when GDELT first saw the story.</small><p role="status">{message}</p></>}
 </article>
 {stock&&<section className="pair"><article>
 <small>NEWS OUTLOOK · 48 HOURS</small><h2>{label}</h2>
 <p>{side==='positive'?'Positive news pressure':side==='negative'?'Negative news pressure':'Mixed or insufficient news'} · {used} directional headlines</p>
 <p>{conflict?'News and model disagree.':!p?'No current price forecast for this stock.':sign==='No signal'?'Model below the directional threshold or sideways.':side==='unclear'?'News does not confirm the model.':'Model and headlines point the same way. This is experimental.'}</p>
 <small>Uses all company matches, independent of display filters. Single-company directional headlines lose half their weight every 12 hours. Later news never rewrites a saved forecast.</small>
 </article><article><small>{fresh?'INTRADAY TO 15:30 IST':'NEXT SESSION'} · PUBLISHED MODEL</small>
 <h2>{sign}</h2>
 {p?<><div className="indices">{['up','side','down'].map(k=><div key={k}>{k}<b>{pct(p[k])}</b></div>)}</div>
 <p>{fresh?fmt(intra.asof)+' · expires '+fmt(intra.expires):'Close '+anchor+' · recorded '+fmt(daily.created)} · {fresh?intra.model:daily.model}</p></>:<p>Waiting for eligible prices. News tone alone cannot give a reliable price probability.</p>}
 <small>Up above +0.5%, down below −0.5%. Direction requires ≥60% and a 15-point lead. Estimates can be wrong.</small>
 </article></section>}
 <EventPanel d={d} company={stock?.id} stories={articles}/>
 <article><div className="between"><h2>{shown.length} headlines</h2><div className="tools">
 <select aria-label="News period" value={hours} onChange={e=>{H(Number(e.target.value));L(15)}}>{[6,24,48,72].map(h=><option key={h} value={h}>Last {h}h</option>)}</select>
 <select aria-label="News tone" value={filter} onChange={e=>{F(e.target.value);L(15)}}>{['all','positive','negative','uncertain'].map(k=><option key={k} value={k}>{k==='all'?'All tones':k}</option>)}</select></div></div>
 {!shown.length&&<p>No matches for these filters. Choose a ticker and try Find latest, or clear filters.</p>}
 {shown.slice(0,limit).map(r=><div className="story33" key={r.url+r.title}><div><span className={'tone33 '+r.tone}>{r.tone}</span> <small>{r.method} · {r.web?'Seen':'Published'} {fmt(r.published)}</small></div>
 <a href={r.url} target="_blank" rel="noreferrer">{r.title} <ExternalLink size={14}/></a>
 <div>{r.symbols?.slice(0,6).map(id=><button key={id} onClick={()=>reset(id,id)}>{id}</button>)}{r.symbols?.length>1&&<small>Multiple companies · excluded from news outlook</small>}</div></div>)}
 {shown.length>limit&&<button onClick={()=>L(limit+15)}>Show more stories</button>}</article>
 <article><h2><Clock3 size={18}/> Earlier news model · Tone comparison</h2>
 <p>{report?.paired||0} verified comparisons · {report?.sessions||0} sessions · {report?.qualified?'Eligible for daily forecasts':'Testing only'}</p>
 {bin&&<p>Similar saved news tone · {bin.samples} observations across {bin.days} sessions{bin.freq?' · historical up frequency '+pct(bin.freq.up):' · insufficient history'}</p>}
 <small>Price baseline vs news blend · Accuracy {pct(report?.price?.accuracy)} vs {pct(report?.trial?.accuracy)} · Log loss {report?.price?.loss?.toFixed(3)??'—'} vs {report?.trial?.loss?.toFixed(3)??'—'}. Lower loss is better. Only scheduled forecasts with known outcomes count.</small></article></div>
}
