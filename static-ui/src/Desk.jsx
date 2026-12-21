import {Compare} from './Insights35'
import React,{useState,useEffect} from 'react'
const pct=x=>x==null?'—':(100*x).toFixed(1)+'%'
const money=x=>Number.isFinite(x)?'₹'+x.toLocaleString('en-IN',{maximumFractionDigits:2}):'—'
const base=s=>s?.replace(/\.NS$/i,'')
const norm=s=>String(s||'').trim().toLowerCase().replace(/\.ns$/,'')
const date=t=>new Date(t).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})
export function signal(p){
 if(!p)return 'No signal'
 const keys=Object.keys(p).sort((a,b)=>p[b]-p[a])
 return keys[0]!=='side'&&p[keys[0]]>=.6&&p[keys[0]]-p[keys[1]]>=.15?keys[0].toUpperCase():'No signal'
}
function directory(data,d){
 const map=new Map()
 for(const list of [data?.prices,d?.research?.stocks,d?.session?.rows,data?.catalogue]){
  for(const r of list||[]){
   const key=base(r.symbol)
   map.set(key,{symbol:key,name:r.name||map.get(key)?.name||key,sector:r.sector||map.get(key)?.sector})
  }
 }
 const valid=new Set((data?.catalogue||[]).map(x=>base(x.symbol)))
 return [...map.values()].filter(r=>!valid.size||valid.has(r.symbol)).sort((a,b)=>a.symbol.localeCompare(b.symbol))
}
function matching(list,q){
 const key=norm(q)
 return list.filter(r=>norm(r.symbol+' '+r.name).includes(key)).sort((a,b)=>Number(norm(b.symbol)===key)-Number(norm(a.symbol)===key))
}
export function Directory({data,d}){
 const [q,Q]=useState(''),[n,N]=useState(0),[selected,S]=useState(null)
 const list=directory(data,d),hits=matching(list,q),stock=hits.find(x=>x.symbol===selected)||hits[n]
 return <article><div className="between"><h2>NSE directory</h2><small>{list.length} companies · {hits.length} matches</small></div>
 <div className="tools"><input aria-label="NSE directory search" placeholder="Company name or NSE symbol" value={q} onChange={e=>{Q(e.target.value);N(0);S(null)}}/>
 <button disabled={!n} onClick={()=>{N(n-10);S(null)}}>Back</button><button disabled={n+10>=hits.length} onClick={()=>{N(n+10);S(null)}}>More</button></div>
 {stock?<div className="labgrid"><div className="shortlist">{hits.slice(n,n+10).map(x=><button key={x.symbol} aria-pressed={x===stock} onClick={()=>S(x.symbol)}>{x.symbol}</button>)}</div><Brief {...{stock,data,d}}/></div>:<p>No matching company in this catalogue.</p>}</article>
}
function Brief({stock,data,d,hi=false,intent='overview'}){
 const [now,set]=useState(Date.now)
 useEffect(()=>{const id=setInterval(()=>set(Date.now()),5000);return ()=>clearInterval(id)},[])
 const eq=x=>base(x.symbol)===stock.symbol
 const daily=d?.research?.stocks?.find(eq),session=d?.session?.rows?.find(eq),f=session?.forecast,price=data?.prices?.find(eq)
 const track=d?.research?.coverage?.performance?.[stock.symbol+'.NS']
 const fresh=f&&Date.parse(f.asof)<=now&&Date.parse(f.expires)>now
 const p=daily?.horizons?.[1],day=d?.research?.anchor
 const recent=(data?.news||[]).filter(n=>n.symbols?.includes(stock.symbol)&&Date.parse(n.published)<=now&&now-Date.parse(n.published)<72*3600000)
 const news=recent.length?recent:session?.news?.length?session.news:daily?.headlines||[]
 const end=new Date(day+'T15:30:00+05:30')
 end.setUTCDate(end.getUTCDate()+1)
 while([0,6].includes(end.getUTCDay()))end.setUTCDate(end.getUTCDate()+1)
 const active=daily?.pending&&Date.parse(daily.created)<=now&&now<end.getTime()
 return <div className="detail"><h3>{stock.name} · {stock.symbol}</h3>
 <small>{stock.sector||'Sector unavailable'} · {price?money(price.close)+' · '+price.session:daily?money(daily.close)+' · '+day:'Daily price unavailable'}</small>
 {daily?.event36?.version===40&&daily.event36.preview39&&<p>{hi?'News ke saath experimental estimate':'Experimental news estimate'} · ↑ {pct(daily.event36.preview39.up)} · ↓ {pct(daily.event36.preview39.down)} · {daily.event36.events.join(' / ')} · {day}</p>}
 {intent==='news'&&<p>{hi?'Neeche company se judi headlines hain.':'Matched headlines are shown below.'}</p>}
 {intent==='risk'&&<p>{hi?'Risk ka estimate purane returns par hai.':'Risk uses the spread of prior remaining-session returns.'}</p>}
 {intent==='accuracy'&&<p>{stock.symbol} · {track?track.n+' verified · '+pct(track.accuracy)+' correct':'No verified outcomes for this stock'}</p>}
 {intent==='accuracy'&&<p>{hi?'Daily model ke sabhi verified results':'All verified daily outcomes'} · {d?.verified||0} · {pct(d?.accuracy)}</p>}
  {daily?.technical?.volatility!=null&&<p>20-session daily volatility · {pct(daily.technical.volatility)} · {daily.technical.range20||'Range unavailable'}</p>}
 {daily?.technical?.walk&&<p>Historical price test · {pct(daily.technical.walk.accuracy)} correct across {daily.technical.walk.n} samples. Live accuracy is tracked separately.</p>}
 {['5','20'].includes(intent)&&<p role="status">{intent} sessions · {daily?.horizons[intent]?'↑ '+pct(daily.horizons[intent].up)+' · → '+pct(daily.horizons[intent].side)+' · ↓ '+pct(daily.horizons[intent].down)+' · '+day:'No estimate for this horizon in the saved batch.'}</p>}
 <h3>Intraday · {fresh?signal(f.probs):'No signal'}</h3>
 {fresh?<p>{date(f.asof)} IST · {money(f.price)} · ↑ {pct(f.probs.up)} · → {pct(f.probs.side)} · ↓ {pct(f.probs.down)} · {f.risk} risk · {f.model}</p>:<p>{hi?'Is stock ka fresh intraday forecast abhi nahi hai.':session?'No fresh eligible bar or insufficient history.':'Outside this intraday watchlist.'}</p>}
 <h3>{hi?'Agla session':'Next session'} · {active?signal(p):'No signal'}</h3>
 {p?<p>{day} · ↑ {pct(p.up)} · → {pct(p.side)} · ↓ {pct(p.down)} · {daily.model}</p>:<p>{hi?'Latest daily batch mein forecast nahi hai.':'No estimate in the latest daily batch.'}</p>}
 <p>{hi?'Directional signal ke liye 60% estimate aur doosri class se 15 points ka gap chahiye. Yeh verified accuracy nahi hai.':'Signals require a leading up or down estimate of 60% or more and a 15-point lead. Estimates are experimental.'}</p>
 {news.slice(0,3).map(x=><p key={x.url}><a href={x.url} target="_blank" rel="noreferrer">{x.title}</a> · {x.tone||x.label} · {x.at?date(x.at)+' IST':x.published}</p>)}
 {!news.length&&<small>{hi?'Koi matching news available nahi hai.':'No matched news available.'}</small>}</div>
}
export function Assistant({data,d}){
 const [hi,H]=useState(true),[q,Q]=useState('SBIN'),[ask,A]=useState(''),[intent,I]=useState('overview')
 const list=directory(data,d),matches=matching(list,q)
 const [clarify,C]=useState(''),[compare,Pair]=useState([])
 const stock=matches.find(r=>norm(r.symbol)===norm(q))||(matches.length===1?matches[0]:null)
 function submit(e){
  e.preventDefault()
  Pair([])
  const clean=t=>norm(t).replace(/[^a-z0-9&-]+/g,' ').trim()
  const text=' '+clean(ask)+' '
  const contains=term=>term&&text.includes(' '+term+' ')
  const ambiguous=contains('tata motors')&&!contains('tmcv')&&!contains('tmpv')
  const candidates=list.filter(x=>{
   const company=clean(x.name).replace(/ (limited|ltd)$/,'')
   return (x.symbol.length>=3&&contains(clean(x.symbol)))||(company.length>=5&&contains(company))||(x.symbol==='SBIN'&&contains('sbi'))
  })
  if(ambiguous){Q('Tata Motors');C('Tata Motors · Select TMCV or TMPV to continue.');return}
  const explicit=candidates.filter(x=>contains(clean(x.symbol))||x.symbol==='SBIN'&&contains('sbi'))
  if(explicit.length===2&&/\b(vs|versus|compare|comparison|aur|and)\b/i.test(ask)){C('');Pair(explicit.map(r=>r.symbol));return}
  if(explicit.length===1&&candidates.length>1&&candidates.every(x=>x===explicit[0]||clean(explicit[0].name).includes(clean(x.name))))candidates.splice(0,candidates.length,explicit[0])
  if(candidates.length>1){C('Multiple matches. Select one ticker before continuing.');return}
  if(candidates.length===1)Q(candidates[0].symbol)
  else if(ask.trim()&&!/^(risk|news|accuracy|forecast|khabar|जोखिम|खबर|sahi)[ ?]*$/i.test(ask.trim())){
   C('Company unclear. Select the ticker and ask Risk, News, Forecast or Accuracy.');return
  }
  C('')
  I(/20\s*(day|session|din)/i.test(ask)?'20':/5\s*(day|session|din)/i.test(ask)?'5':/risk|loss|nuksan|जोखिम/i.test(ask)?'risk':/news|khabar|खबर/i.test(ask)?'news':/accuracy|sahi|सही/i.test(ask)?'accuracy':'overview')
 }
 return <article><div className="between"><h2>AI research assistant</h2><button onClick={()=>H(!hi)}>{hi?'English':'Hinglish'}</button></div>
 <p>{hi?'Company select karo aur forecast, news, risk ya accuracy pucho.':'Select a company and ask about forecasts, news, risk or accuracy.'}</p>
 <small>Local answers from model outputs and saved headlines · Try “Compare SBI vs TCS” or “INFY 20 din” · No external chat API</small>
 <form className="tools" onSubmit={submit}><input aria-label="Assistant stock" value={q} onChange={e=>{Q(e.target.value);C('');Pair([]);I('overview')}} list="companies" /><datalist id="companies">{matches.slice(0,30).map(x=><option key={x.symbol} value={x.symbol}>{x.name}</option>)}</datalist>
 <input aria-label="Research question" placeholder={hi?'SBIN ka risk kya hai?':'What is the risk?'} value={ask} onChange={e=>A(e.target.value)}/><button type="submit">Ask</button></form>
 {compare.length?<Compare symbols={compare} d={d}/>:clarify?<p role="status">{clarify}</p>:stock?<Brief {...{stock,data,d,hi,intent}}/>:<p>{matches.length?'Select one ticker.':'No company found.'}</p>}</article>
}
export function FundDesk({view}){
 const funds=view?.funds||{},[q,Q]=useState(''),[sip,S]=useState(5000),[rate,R]=useState(8),[years,Y]=useState(10)
 const rows=(funds.items||[]).filter(r=>norm(r.name+' '+r.scheme+' '+r.category).includes(norm(q)))
 const m=Number(years)*12,i=Number(rate)/1200
 const valid=sip>0&&sip<=1e8&&Number.isInteger(m)&&m>=12&&m<=480&&rate!==''&&i>=-.02&&i<=.025
 return <><article><div className="between"><h2>Mutual fund comparison</h2><input aria-label="Search funds" placeholder="Scheme, code or category" value={q} onChange={e=>Q(e.target.value)}/></div>
 <p>{funds.items?.length||0} of {funds.requested||0} configured schemes · MFAPI · Annualized NAV returns · Compare similar categories</p>
 <div className="scroll"><table><thead><tr>{['Scheme','NAV','As of','1Y','3Y','5Y','Volatility','Max drawdown'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{rows.map(r=><tr key={r.scheme}><td className="scheme">{r.name}<br/><small>{r.scheme} · {r.category} {r.cached?'· Cached':''}</small></td><td>₹{r.latest_nav.toFixed(4)}</td><td>{r.as_of}</td>{[1,3,5].map(k=><td key={k}>{pct(r.returns[k])}</td>)}<td>{pct(r.volatility)}</td><td>{pct(r.max_drawdown)}</td></tr>)}</tbody></table></div>
 {!rows.length&&<p>{q?'No matching scheme.':'Waiting for NAV data. Check MF_SCHEMES and scan logs.'}</p>}
 <small>Volatility uses monthly observations. Drawdown covers available NAV history. Past returns do not predict future performance.</small></article>
 <article><h2>SIP scenario</h2><div className="tools">{[['Monthly ₹',sip,S],['Annual rate %',rate,R],['Years',years,Y]].map(([k,v,set])=><label key={k}>{k} <input type="number" value={v} onChange={e=>set(e.target.value)}/></label>)}</div>
 <h3>{valid?'Invested '+money(m*sip)+' · Scenario '+money(i===0?m*sip:sip*Math.expm1(m*Math.log1p(i))/i):'Use ₹1–10 crore, −24% to 30%, and 1–40 years in whole months.'}</h3>
 <small>Month-end deposits at an assumed constant monthly rate. Excludes taxes and fees.</small></article></>
}
export function Quality({view}){
 const l=view?.learning
 return <article><h2>Intraday learning · {l?.stage||'Waiting'}</h2>
 <div className="indices">{[['Verified',view?.verified??0],['All accuracy',view?.verified?pct(view.correct/view.verified):'—'],['Signals verified',view?.signalCount??0],['Signal accuracy',view?.signalCount?pct(view.signalCorrect/view.signalCount):'—']].map(([k,v])=><div key={k}>{k}<b>{v}</b></div>)}</div>
 <p>{l?.samples||0} prior outcomes · {l?.dates||0} sessions · Training requires 150 outcomes, 5 sessions and all three directions.</p>
 <p>{l?.pairs||0} paired forecasts · {l?.sessions||0} paired sessions · Accuracy {pct(l?.baseline?.accuracy)} vs {pct(l?.challenger?.accuracy)} · Log loss {l?.baseline?.loss?.toFixed(3)||'—'} vs {l?.challenger?.loss?.toFixed(3)||'—'}</p>
 <small>Context adds headline tone, global indices, Nifty and peer trends. Activation requires 300 paired outcomes across 10 sessions, over 2% lower log loss and no accuracy decline. Repeated calls can overlap.</small></article>
}
