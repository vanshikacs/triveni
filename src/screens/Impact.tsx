
import { useEffect,useState } from 'react';
import { useInterface,words } from '../lib/interface';
import { request } from '../lib/live';
import { Button } from '../components/ui';
import { useTask } from '../lib/workflow';
type PublicStats={civic_incidents:number;verified_repairs:number;consented_contributions:number;minimum_sample:number;monthly_contributions:{month:string;n:number}[];scorecards:{district:string;department:string;sample:number;verified:number;reviewed_in_target:number;category:string;p2:number;score:number|null;rank:number|null}[]};
export function PublicOutcomes(){
 const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);const task=useTask(),[data,setData]=useState<PublicStats|null>(null);
 const load=async()=>setData(await request('/impact',{}));useEffect(()=>{void task.run(load);},[]); // eslint-disable-line react-hooks/exhaustive-deps
 return <section className="service-card space-y-3"><h2>{t('Public civic outcomes','सार्वजनिक नागरिक परिणाम')}</h2>{data&&<>
 <div className="metric-grid">{[[t('Civic incidents','नागरिक घटनाएँ'),data.civic_incidents],[t('Verified repairs','सत्यापित समाधान'),data.verified_repairs],[t('Shared contributions','साझा योगदान'),data.consented_contributions]].map(([k,v])=><article key={k}><strong>{v}</strong><span>{k}</span></article>)}</div>
 <h3>{t('District scorecards','ज़िला प्रदर्शन')}</h3><p>{t('Published for groups with at least five routine civic incidents.','कम से कम पाँच सामान्य नागरिक घटनाओं वाले समूह प्रकाशित होते हैं।')}</p>
 {data.scorecards.map(r=><p key={r.district+r.department+r.category}>{r.district} · {r.department} · {r.category} · 90 days · {r.p2} P2 · {r.score===null?'Insufficient feedback':('Demo score '+r.score)} {r.rank&&' · Rank '+r.rank} · {r.verified}/{r.sample} {t('verified','सत्यापित')} · {r.reviewed_in_target} {t('reviewed on time','समय पर समीक्षा')}</p>)}
 {data.monthly_contributions.map(r=><p key={r.month}>{r.month} · {r.n} {t('consented contributions','सहमति वाले योगदान')}</p>)}</>}
 {task.error&&<p role="alert">{task.error}</p>}<Button disabled={task.busy} onClick={()=>void task.run(load)}>{t('Refresh public totals','सार्वजनिक आँकड़े रीफ़्रेश करें')}</Button></section>;
}
export default function Impact(){
 const {locale}=useInterface(),t=(a:string,b:string)=>words(locale,a,b);
 return <section className="citizen-page space-y-4"><h1>{t('Impact and vision','प्रभाव और दृष्टि')}</h1>
 <p>{t('Citizens describe what happened in their own language. Officers verify the evidence, identify the responsible desk and coordinate a single repair for related reports.','नागरिक अपनी भाषा में घटना बताते हैं। अधिकारी साक्ष्य जाँचते हैं, ज़िम्मेदार विभाग तय करते हैं और संबंधित शिकायतों के लिए एक मरम्मत का समन्वय करते हैं।')}</p>
 <a className="quiet-btn" href="#samman/departments">Department rankings and scorecards →</a><PublicOutcomes/><article className="service-card"><h2>{t('District pilot','ज़िला पायलट')}</h2><p>{t('Begin with approved or synthetic records. Train officers, supervisors, emergency operators and assisted-service staff. Validate rural and urban coverage and dialects before independent security, privacy and accessibility review. Department agreements precede wider rollout.','स्वीकृत या काल्पनिक रिकॉर्ड से शुरुआत। अधिकारियों, पर्यवेक्षकों, आपात ऑपरेटरों और सहायता कर्मियों को प्रशिक्षण दें। स्वतंत्र जाँच से पहले ग्रामीण और शहरी कवरेज और बोलियों का परीक्षण करें। विस्तार के लिए विभागीय समझौते आवश्यक हैं।')}</p></article>
 <article className="service-card"><h2>{t('Proposed funding model','प्रस्तावित वित्तीय मॉडल')}</h2><p>{t('Essential citizen reporting and emergency assistance are free. Proposed revenues are institutional licensing, support contracts, department integration, emergency communication deployments and workforce training. Pilot measurement will track acknowledgment time, verified repairs, duplicate work and equitable access.','नागरिक रिपोर्टिंग और आपात सहायता निःशुल्क हैं। प्रस्तावित आय संस्थागत लाइसेंस, सहायता अनुबंध, एकीकरण और प्रशिक्षण से होगी। पायलट में स्वीकृति समय, सत्यापित समाधान, दोहराए गए कार्य और समावेश का मापन होगा।')}</p></article>
 <p><a href="https://jansunwai.up.nic.in/">Jansunwai</a> · <a href="tel:1076">1076</a> · <a href="tel:112">112</a></p><a className="primary-link" href="#jury">{t('Explore the jury demonstration','जूरी प्रदर्शन देखें')}</a></section>;
}
