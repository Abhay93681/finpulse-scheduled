import React,{useState} from 'react'
const pct=n=>Number.isFinite(n)?(n*100).toFixed(2)+'%':'—'
const ist=s=>new Date(s).toLocaleString('en-IN',{timeZone:'Asia/Kolkata'})+' IST'
const runLink=id=><a target="_blank" rel="noreferrer" href={'https://github.com/Abhay93681/finpulse-scheduled/actions/runs/'+id}>Run {id} ↗</a>
export default function Evidence43({d,system=false}){
 const [cost,setCost]=useState('0.20')
 const r=d?.research,s=r?.schedule43,m=r?.feedback43,p=r?.paper43
 if(system)return <section className="fp40"><h3>GitHub schedule check</h3>
 <p>Latest automatic trigger · {s?.state||'Waiting for GitHub'} {s?.at&&ist(s.at)} {s?.id&&runLink(s.id)}</p>
 {s?.confirmed?<p>Scheduled daily scan completed · {ist(s.finished)} · {runLink(s.confirmed)}</p>:<p>No successful scheduled scan confirmed in the checked runs. Manual, skipped and push runs do not count.</p>}
 {r?.run?.pricePaused&&<p>Individual price requests paused after a provider rate limit. Unscanned symbols remain eligible.</p>}</section>
 if(!m)return null
 const valid=cost!==''&&Number.isFinite(+cost)&&+cost>=0&&+cost<=10
 const net=valid&&p?.mean!=null?p.mean-(+cost/100):null
 return <article className="fp40"><small>FORWARD TEST · LATEST 60 RESOLVED DATES</small>
 <h2>Learning from verified errors</h2>
 <p>Each resolved outcome counts once. New estimates are compared with the original on the same stock and date. The experiment runs separately from published forecasts.</p>
 <div className="cells40">{[['Outcomes used',m.learned],['Dates',m.dates],['Paired tests',m.paired],['Paired dates',m.sessions]].map(([k,v])=><section key={k}><small>{k}</small><strong>{v}</strong></section>)}</div>
 {m.last&&<p>Last verified · {ist(m.last)}</p>}
 <div className="grid40"><b>Model</b><b>Accuracy</b><b>Brier</b><b>Log loss</b>{[['Published',m.original],['Trial',m.adjusted]].map(([k,v])=><React.Fragment key={k}><span>{k}</span><span>{pct(v.accuracy)}</span><span>{v.brier?.toFixed(4)??'—'}</span><span>{v.loss?.toFixed(4)??'—'}</span></React.Fragment>)}</div>
 <p>{m.better?'Trial met the comparison criteria. Still paper only.':'Improvement unconfirmed. Requires 300 pairs over 20 dates, lower Brier, over 2% lower log loss, wins on most dates and no accuracy decline overall or across classes.'}</p>
 <h3>Morning entry paper test</h3>
 <p>Strong UP signals only · next open to same-day close · equal weight per stock and day. {p?.trades||0} simulated entries over {p?.days||0} dates. Missing open or close: {p?.missing||0}.</p>
 <label>Assumed round-trip costs (%) <input type="number" min="0" max="10" step="0.01" value={cost} onChange={e=>setCost(e.target.value)}/></label>
 <p>{!valid?'Enter a cost from 0 to 10%.':net==null?'Waiting for eligible opening prices and verified closes.':'Average basket return per active day · Gross '+pct(p.mean)+' · After assumed costs '+pct(net)}</p>
 <small>Illustrative cost only. Assumes fills at the recorded open and close. Actual execution, fees and slippage vary. A 10 AM purchase has a different entry price.</small></article>
}
