import React,{useState,useEffect,useMemo} from 'react'
import {BriefcaseBusiness,Plus,Download,Upload,Pencil,Trash2,ShieldCheck} from 'lucide-react'
import './portfolio48.css'

const KEY='fp-portfolio48'
const money=n=>Number.isFinite(n)?'₹'+n.toLocaleString('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2}):'—'
const pct=n=>Number.isFinite(n)?(100*n).toFixed(1)+'%':'—'
const today=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date())
const dateOk=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d
const goodSymbol=s=>typeof s==='string'&&/^[A-Z0-9&._-]{1,40}\.(NS|BO)$/.test(s)
const number=(v,min,max)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max
const safeLot=x=>x&&typeof x.id==='string'&&x.id.length>0&&x.id.length<=100&&goodSymbol(x.symbol)&&dateOk(x.date)&&x.date<=today()&&Number.isSafeInteger(x.qty)&&number(x.qty,1,1e8)&&number(x.price,.01,1e9)&&number(x.fees,0,1e9)
const validProbs=p=>p&&['up','side','down'].every(k=>number(p[k],0,1))&&Math.abs(p.up+p.side+p.down-1)<.00001
function decode(raw){
 const parsed=JSON.parse(raw),items=Array.isArray(parsed)?parsed:parsed?.version===1?parsed.lots:null
 if(!Array.isArray(items)||items.length>2000||!items.every(safeLot)||new Set(items.map(x=>x.id)).size!==items.length)throw Error('Invalid portfolio data; original data preserved.')
 return items.map(({id,symbol,date,qty,price,fees})=>({id,symbol,date,qty,price,fees}))
}
function read(){
 try{return{lots:decode(localStorage.getItem(KEY)||'[]'),error:''}}
 catch(e){return{lots:[],error:'Saved holdings could not be loaded. Export the original browser data before editing. '+e.message}}
}
function expiry(anchor,h){
 if(!dateOk(anchor))return NaN
 let d=new Date(anchor+'T15:30:00+05:30')
 for(let i=0;i<h;){d.setUTCDate(d.getUTCDate()+1);if(![0,6].includes(d.getUTCDay()))i++}
 return d.getTime()
}
function evidence(s,anchor,h,now){
 const p=s?.horizons?.[h]
 if(!validProbs(p)||!dateOk(anchor)||!number(s?.close,.000001,1e10))return null
 const historical=now>=expiry(anchor,h)||(h===1&&s.pending===false)||!s.created||!Number.isFinite(Date.parse(s.created))||Date.parse(s.created)>now
 return {p,historical}
}
const blank=()=>({symbol:'',qty:'',price:'',date:today(),fees:'0'})

export function Learning48({d}){
 const q=d?.research?.quality48,o=q?.overall,history=d?.research?.int47?.historical
 return <article className="portfolio48 audit48"><div className="between"><h2>Verified model reliability</h2><ShieldCheck size={20}/></div>
 <p>Completed next-session forecasts only · last {q?.windowDays??100} calendar days. The same outcomes are used for both model and always-sideways baseline.</p>
 <div className="portfolio-metrics">{[['Verified forecasts',o?.n??'—'],['Direction accuracy',pct(o?.accuracy)],['Always-sideways baseline',pct(o?.baseline)],['Up-call precision',pct(o?.upPrecision)],['Down-call precision',pct(o?.downPrecision)],['Brier score (lower is better)',o?.brier?.toFixed(3)??'—']].map(([k,v])=><div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>
 <p>{o?.days??0} verified anchor dates · {o?.upCalls??0} up calls · {o?.downCalls??0} down calls. {o?.n?'This is historical forward-test evidence, not a return forecast.':'Waiting for verified ledger evidence.'}</p>
 <h3>Automatic historical learning</h3><p>{d?.research?.int47?.cached??'—'} cached stocks · {history?.rows??'—'} training samples · {history?.days??'—'} sessions</p><p>{history?.reason||'Waiting for scheduled historical review.'}</p>
 <small>Reuses already downloaded completed bars before training. Verified outcomes are immutable. Model promotion still requires paired forward evidence; no personal holdings are used.</small>
 </article>
}

export default function Portfolio48({d,data}){
 const [initial]=useState(read),[lots,L]=useState(initial.lots),[error,E]=useState(initial.error),[status,S]=useState(''),[form,F]=useState(blank),[term,T]=useState(''),[edit,I]=useState(null),[confirm,C]=useState(null),[h,H]=useState(1),[now,N]=useState(Date.now()),[locked,Lock]=useState(Boolean(initial.error))
 useEffect(()=>{const id=setInterval(()=>N(Date.now()),30000);return()=>clearInterval(id)},[])
 useEffect(()=>{const handler=e=>{if(e.key===KEY||e.key===null){const r=read();L(r.lots);E(r.error);Lock(Boolean(r.error));I(null);C(null);F(blank());T('');S('Portfolio changed in another tab.')}};window.addEventListener('storage',handler);return()=>window.removeEventListener('storage',handler)},[])
 const stocks=d?.research?.stocks||[],anchor=d?.research?.anchor
 const catalogue=useMemo(()=>{const map=new Map();for(const s of [...(data?.catalogue||[]),...stocks])if(goodSymbol(s.symbol))map.set(s.symbol,s);return [...map.values()]},[data,stocks])
 const stockMap=new Map(stocks.map(s=>[s.symbol,s])),names=new Map(catalogue.map(s=>[s.symbol,s.name]))
 const prices=new Map()
 for(const p of [...(data?.prices||[]),...stocks.map(s=>({symbol:s.symbol,close:s.close,session:anchor}))])if(goodSymbol(p.symbol)&&dateOk(p.session)&&p.session<=today()&&number(p.close,.000001,1e10)&&(!prices.has(p.symbol)||prices.get(p.symbol).session<p.session))prices.set(p.symbol,p)
 const audit=d?.research?.quality48?.stocks||{},risk=new Map((d?.research?.int47?.stocks||[]).map(s=>[s.symbol,s.risk]))
 const cost=x=>x.qty*x.price+x.fees
 const value=x=>{const p=prices.get(x.symbol);return p&&p.session>=x.date?x.qty*p.close:null}
 const invested=lots.reduce((a,x)=>a+cost(x),0),priced=lots.filter(x=>value(x)!=null),covered=priced.reduce((a,x)=>a+cost(x),0),mark=priced.reduce((a,x)=>a+value(x),0)
 const allocation=new Map();for(const x of lots)allocation.set(x.symbol,(allocation.get(x.symbol)||0)+cost(x))
 const query=term.trim().toUpperCase(),exact=catalogue.find(s=>s.symbol===query||s.symbol===query+'.NS')
 const matches=query?(exact?[exact]:catalogue.filter(s=>(s.symbol+' '+(s.name||'')).toUpperCase().includes(query)).slice(0,8)):[]
 function store(items,msg){
  try{
   if(locked)throw Error('Storage is locked to protect unrecognized data.')
   if(items.length>2000)throw Error('Portfolio limit: 2,000 lots.')
   localStorage.setItem(KEY,JSON.stringify({version:1,lots:items}));L(items);E('');S(msg);return true
  }catch(e){E('Not saved: '+e.message);return false}
 }
 function choose(x){F(f=>({...f,symbol:x.symbol}));T(x.symbol)}
 function reset(){F(blank());I(null);T('')}
 function add(e){
  e.preventDefault()
  if(!form.symbol||!catalogue.some(s=>s.symbol===form.symbol)&&!lots.some(s=>s.symbol===form.symbol)){E('Select a stock from the search results.');return}
  const item={id:edit||globalThis.crypto?.randomUUID?.()||Date.now()+'-'+Math.random(),symbol:form.symbol,qty:Number(form.qty),price:Number(form.price),date:form.date,fees:Number(form.fees||0)}
  if(!safeLot(item)){E('Use a valid purchase date, positive whole quantity, purchase price and nonnegative fees.');return}
  if(store(edit?lots.map(x=>x.id===edit?item:x):[item,...lots],edit?'Holding updated.':'Holding saved.'))reset()
 }
 function modify(x){I(x.id);F({...x,qty:String(x.qty),price:String(x.price),fees:String(x.fees)});T(x.symbol);S('');C(null)}
 function download(){
  try{const raw=locked?localStorage.getItem(KEY):JSON.stringify({version:1,lots},null,2);if(raw==null)throw Error('No saved data');const url=URL.createObjectURL(new Blob([raw],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='finpulse-portfolio.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);S('Private backup downloaded. Keep it secure.')}catch(e){E(e.message)}
 }
 async function upload(e){
  const file=e.target.files?.[0];e.target.value='';if(!file)return
  try{if(file.size>2e6)throw Error('Backup too large.');const items=decode(await file.text())
   const current=read();if(current.error||locked)throw Error('Existing storage is unreadable; no changes made.')
   const map=new Map(current.lots.map(x=>[x.id,x]))
   let added=0
   for(const x of items){if(map.has(x.id)){if(JSON.stringify(map.get(x.id))!==JSON.stringify(x))throw Error('Conflicting holding ID. No changes made.')}else{map.set(x.id,x);added++}}
   store([...map.values()],added+' holdings merged from backup.')
  }catch(e){E('Import failed: '+e.message)}
 }
 return <div className="portfolio48">
 <article><div className="between"><div><h2>My holdings</h2><small>Private portfolio tracker · Stored on this browser only</small></div><BriefcaseBusiness className="portfolio-icon"/></div>
 <div className="portfolio-metrics">{[['Total purchase cost',money(invested)],['Dated market value',priced.length?money(mark):'—'],['Unrealized P/L',priced.length?money(mark-covered):'—'],['Return on priced lots',covered?pct((mark-covered)/covered):'—']].map(([k,v],i)=><div key={k}><small>{k}</small><strong className={i>=2&&priced.length?(mark>=covered?'positive':'negative'):''}>{v}</strong></div>)}</div>
 <small>{priced.length}/{lots.length} lots valued using saved daily closes · {money(covered)} purchase cost covered. Excludes exit charges/taxes, dividends and corporate-action adjustments. Quotes may be delayed or stale.</small>
 <div className="tools portfolio-actions"><button onClick={download}><Download size={16}/> Export backup</button><label className="import48"><Upload size={16}/> Import backup<input type="file" accept=".json,application/json" onChange={upload} disabled={locked}/></label></div>
 </article>
 <article><h2>{edit?'Edit holding':'Add purchased shares'}</h2>
 <form onSubmit={add} className="portfolio-form">
 <label className="portfolio-company">Company / ticker<input aria-label="Portfolio stock" placeholder="e.g. BEL, SBIN or company name" value={term} onChange={e=>{T(e.target.value);F(f=>({...f,symbol:''}))}} autoComplete="off" required disabled={locked}/></label>
 {query&&!form.symbol&&<div className="portfolio-matches">{matches.map(s=><button type="button" key={s.symbol} onClick={()=>choose(s)}>{s.symbol} · {s.name||s.symbol}</button>)}{!matches.length&&<small>No matching listed stock in the current catalogue.</small>}</div>}
 {form.symbol&&<small className="portfolio-matches">Selected: {form.symbol} · {names.get(form.symbol)||''}</small>}
 <label>Quantity<input aria-label="Quantity" type="number" min="1" max="100000000" step="1" required value={form.qty} onChange={e=>F(f=>({...f,qty:e.target.value}))}/></label>
 <label>Buy price (₹)<input aria-label="Buy price" type="number" min=".01" max="1000000000" step="any" required value={form.price} onChange={e=>F(f=>({...f,price:e.target.value}))}/></label>
 <label>Purchase date<input aria-label="Purchase date" type="date" max={today()} required value={form.date} onChange={e=>F(f=>({...f,date:e.target.value}))}/></label>
 <label>Entry fees (₹)<input aria-label="Entry fees" type="number" min="0" max="1000000000" step="any" value={form.fees} onChange={e=>F(f=>({...f,fees:e.target.value}))}/></label>
 <div className="tools"><button className="primary" disabled={locked||!form.symbol}><Plus size={16}/>{edit?'Save changes':'Save holding'}</button>{edit&&<button type="button" onClick={reset}>Cancel</button>}</div>
 </form>{error&&<p role="alert" className="negative">{error}</p>}{status&&<p role="status">{status}</p>}
 </article>
 <article><div className="between"><h2>Holdings &amp; future outlook</h2><div className="range">{[1,5,20].map(n=><button key={n} aria-pressed={h===n} onClick={()=>H(n)}>{n===1?'1 session':n+' sessions'}</button>)}</div></div>
 <p>Experimental probabilities of a price move beyond ±0.5% from the forecast's dated close, not from your buy price. Not a probability of your personal profit. Weekend-only expiry is conservative; exchange holidays may differ.</p>
 {!lots.length&&<div className="portfolio-empty"><BriefcaseBusiness/><b>No holdings yet</b><small>Save a purchased stock above to track its next forecast.</small></div>}
 {lots.map(x=>{
   const p=prices.get(x.symbol),v=value(x),profit=v==null?null:v-cost(x),s=stockMap.get(x.symbol),ev=evidence(s,anchor,h,now),a=audit[x.symbol],r=risk.get(x.symbol)||[]
   return <section className="holding48" key={x.id}><div className="holding-info"><div className="between"><div><h3>{x.symbol.replace(/\.(NS|BO)$/,'')}</h3><small>{names.get(x.symbol)||x.symbol}</small></div><div className="tools"><button aria-label={'Edit '+x.symbol} onClick={()=>modify(x)}><Pencil size={15}/></button><button aria-label={'Remove '+x.symbol} onClick={()=>C(x.id)}><Trash2 size={15}/></button></div></div>
    {confirm===x.id&&<div className="tools"><small>Remove this saved lot? This is not a market sell order.</small><button onClick={()=>{if(store(lots.filter(y=>y.id!==x.id),'Holding removed.')){C(null);if(edit===x.id)reset()}}}>Confirm remove</button><button onClick={()=>C(null)}>Cancel</button></div>}
    <div className="holding-numbers"><div><small>Quantity × buy price</small><b>{x.qty.toLocaleString('en-IN')} × {money(x.price)}</b><small>{x.date}</small></div><div><small>Saved close</small><b>{p?money(p.close):'—'}</b><small>{p?.session||'Unavailable'}</small></div><div><small>Unrealized P/L</small><b className={profit==null?'':profit>=0?'positive':'negative'}>{money(profit)}</b><small>{profit==null?'No post-entry price':pct(profit/cost(x))}</small></div><div><small>Purchase cost weight</small><b>{pct(allocation.get(x.symbol)/invested)}</b><small>All lots of this stock</small></div></div>
    {r.length>0&&<p className="risk48">{r.join(' · ')}</p>}
   </div><div className="holding-pred"><div className="between"><h3>{h}-session forecast</h3><small>{ev?(ev.historical?'Historical / expired':'Experimental'):'No estimate'}</small></div>
   {ev?<><small>Anchor {anchor} · {money(s.close)} · {h===1?s.model||'Published model':'Technical model'}</small><div className="allocation48" role="img" aria-label={'Up '+pct(ev.p.up)+', sideways '+pct(ev.p.side)+', down '+pct(ev.p.down)}>{['up','side','down'].map(k=><i key={k} className={k} style={{width:pct(ev.p[k])}}/>)}</div><div className="holding-probs">{['up','side','down'].map(k=><div key={k} className={k==='up'?'positive':k==='down'?'negative':''}><small>{k==='side'?'Sideways':k==='up'?'Up':'Down'}</small><b>{pct(ev.p[k])}</b></div>)}</div></>:<p>No matching published forecast for this horizon. Latest batch may not cover this stock.</p>}
   <div className="evidence48"><small>Verified direction accuracy · {a?.n||0} outcomes / {a?.days||0} dates</small><b>{pct(a?.accuracy)}{a?.n?' · Always-sideways '+pct(a.baseline):''}</b><small>{(a?.days||0)<20?'Limited evidence; not validated for investment.':'Historical evidence only; returns not measured.'}</small></div>
   </div></section>
 })}
 </article>
 <Learning48 d={d}/>
 </div>
}
