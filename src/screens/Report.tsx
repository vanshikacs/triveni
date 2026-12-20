import { presentation, workspaceSession } from '../lib/workspace';
import StatusAudio from '../components/StatusAudio';
import {departmentName} from '../lib/vera';
import { ReceiptAssessment } from './CaseAssessment';
import WhatsAppUpdates from '../components/WhatsAppUpdates';
import { useEffect, useRef, useState } from 'react';
import { AudioCapture, speak } from './JanVaani';
import { Camera, Check, ChevronRight, ImagePlus, Loader2, MapPin, Mic, Square, Trash2, Waves } from 'lucide-react';
import { useStore } from '../lib/store';
import { SAMPLE_COMPLAINTS, CATEGORY_LABEL, placeById } from '../lib/seed';
import { REVIEW_THRESHOLD } from '../lib/pipeline';
import { Badge, Button, PRIORITY_META, cx, useToast } from '../components/ui';
import { navigate } from '../App';
import type { Analysis, Channel, Lang } from '../lib/types';
import { headersFor, pathFor, request, type Decision, type Ticket, useReceipt } from '../lib/live';
import { EvidenceForm } from './CaseHistory';
import { takeVoiceEntry, useInterface } from '../lib/interface';
import { errorText, human, readPhoto } from '../lib/workflow';
import IncidentPin from './IncidentPin';
import lgd from '../../data/lgd_up.json';

const T = {
  hi: {
    title: 'शिकायत दर्ज करें',
    sub: 'अपनी समस्या अपने शब्दों में लिखें या बोलें। गांव या मोहल्ले का नाम ज़रूर बताएं।',
    complaint: 'आपकी शिकायत', location: 'स्थान (गांव, ब्लॉक, जिला)', photo: 'फ़ोटो जोड़ें (वैकल्पिक)',
    samples: 'उदाहरण चुनें', submit: 'शिकायत भेजें', voice: 'नमूना वॉइस नोट', dictate: 'बोलकर लिखें',
  },
  en: {
    title: 'Report an issue',
    sub: 'Describe the problem in your own words, by typing or speaking. Include your village or ward.',
    complaint: 'Your complaint', location: 'Location (village, block, district)', photo: 'Add a photo (optional)',
    samples: 'Try an example', submit: 'Submit complaint', voice: 'Sample voice note', dictate: 'Dictate',
  },
};

const languageOptions={hi:'हिन्दी',en:'English',hinglish:'Hinglish',awa:'अवधी',bho:'भोजपुरी'};
const languageSamples={
 hi:'हमारे मोहल्ले में तीन दिन से पानी नहीं आ रहा है।',en:'Our village has had no water supply for three days.',
 hinglish:'Hamare area mein 3 din se water supply nahi aa rahi hai.',awa:'हमरे गाँव मा तीन दिन से पानी नाहीं आवत है।',bho:'हमनी के गाँव में तीन दिन से पानी नइखे आवत।'
};
type ReportLanguage=keyof typeof languageOptions;
type Answer={key:string;value:string};
type Preview={reported_duration:string|null;possible_related:boolean;question?:{key:string;text:string}|null;proposed_tickets:string[];decision:Decision & {language:ReportLanguage;location:string|null};normalized:string;fallback:string|null;model:string|null;reported_people:number|null};
const severityNames:Record<string,string>={P1:'Critical · तत्काल',P2:'High · उच्च',P3:'Medium · मध्यम',P4:'Low · कम'};

const STEPS = [
  'Understanding the complaint',
  'Extracting issue and urgency',
  'Identifying location',
  'Checking related incidents',
  'Preparing routing recommendation',
];

type SR = { lang: string; interimResults: boolean; continuous: boolean; start: () => void; stop: () => void; onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null; onerror: (() => void) | null; onend: (() => void) | null };

export default function Report({ walkthrough = false,mode }: { walkthrough?: boolean;mode?:string }) {
  const { submit } = useStore();
  const toast = useToast();
  const {locale}=useInterface();
  const [localLang,setLocalLang]=useState<Lang>('hi');
  const lang=walkthrough?localLang:locale;
  const [voiceStatus,setVoiceStatus]=useState('');
  const [captureName,setCaptureName]=useState('');
  useEffect(()=>{if(walkthrough||!mode)return;
    const id=mode==='photo'?'photo-options':mode==='voice'?'voice-report':'complaint';
    document.getElementById(id)?.focus({preventScroll:true});},[walkthrough,mode]);
  const live = useReceipt(!walkthrough);
  const draftKey='triveni-opt-in-draft';
  const [keepDraft,setKeepDraft]=useState(!walkthrough && !!workspaceSession.getItem(draftKey));
  const [text, setText] = useState(walkthrough ? SAMPLE_COMPLAINTS[0].text : workspaceSession.getItem(draftKey)||'');
  const [gpsStatus,setGpsStatus]=useState(''),[devicePosition,setDevicePosition]=useState('');
  const [pinSource,setPinSource]=useState('');
  function applyPin(pin:string,source='map_pin'){setPinSource(source);setLocation(v=>[v.replace(/GPS .*/,'').trim().slice(0,220),pin].filter(Boolean).join(' '));setGpsStatus('Incident position added. You can edit it before submission.');}
  const [attachment,setAttachment]=useState<File|null>(null);
  const previewImage=useRef<HTMLImageElement>(null);
  const [recording,setRecording]=useState<File|null>(null),[transcript,setTranscript]=useState('');
  const [voiceMethod,setVoiceMethod]=useState<'dictation'|'recording'>('dictation');
  useEffect(()=>{
    if(!attachment||!previewImage.current)return;
    const url=URL.createObjectURL(attachment);
    previewImage.current.src=url;
    return ()=>URL.revokeObjectURL(url);
  },[attachment]);
  useEffect(()=>{if(walkthrough)return;if(keepDraft && !live.record)workspaceSession.setItem(draftKey,text);else workspaceSession.removeItem(draftKey);},[keepDraft,text,live.record,walkthrough]);
  const [location, setLocation] = useState(walkthrough ? 'Sarai Devipur, Haidergarh, Barabanki' : '');
  const [locationId, setLocationId] = useState('');
  const [showLocation,setShowLocation]=useState(false);
  const [reportLanguage,setReportLanguage]=useState<ReportLanguage>(lang);
  const [review,setReview]=useState<{key:string;result:Preview;ticket:Ticket}|null>(null),[checking,setChecking]=useState(false),[previewError,setPreviewError]=useState(''),[sample,setSample]=useState(false);
  const [answers,setAnswers]=useState<Answer[]>([]),[answer,setAnswer]=useState(''),[auto,setAuto]=useState(false);
  const controller=useRef<AbortController|null>(null);
  const attempt=useRef<{key:string;ticket:Ticket}|null>(null);
  const signature=JSON.stringify([text.trim(),location.trim(),locationId,mode==='emergency',reportLanguage,answers]);
  const reviewed=review?.key===signature?review:null;
  const locationVisible=walkthrough||showLocation||!!attachment||!!text.trim();
  const cache=useRef(new Map<string,{result:Preview;ticket:Ticket}>());
  async function assessDraft(content=text,area=locationId,landmark=location,notes=answers,language=reportLanguage){
    if(!content.trim())return;
    const key=JSON.stringify([content.trim(),landmark.trim(),area,mode==='emergency',language,notes]);
    controller.current?.abort();
    const saved=cache.current.get(key);
    if(saved){setReview({key,...saved});setChecking(false);setPreviewError('');return;}
    const abort=new AbortController();controller.current=abort;
    const ticket=attempt.current?.key===key?attempt.current.ticket:{request_id:crypto.randomUUID(),token:crypto.randomUUID()+crypto.randomUUID()};
    attempt.current={key,ticket};setChecking(true);setPreviewError('');
    try{const result=await request<Preview>('/intake-preview',headersFor(ticket),{request_id:ticket.request_id,text:content.trim(),location:landmark.trim(),location_id:area||null,emergency:mode==='emergency',answers:notes,preferred_language:language},abort.signal);
      if(!abort.signal.aborted){if(cache.current.size>=8)cache.current.delete(cache.current.keys().next().value!);cache.current.set(key,{ticket,result});setReview({key,ticket,result});}
    }catch(e){if(!abort.signal.aborted)setPreviewError(errorText(e));}finally{if(controller.current===abort)setChecking(false);}
  }
  useEffect(()=>()=>controller.current?.abort(),[]);
  useEffect(()=>{
    if(!auto||walkthrough||sample||live.record||text.trim().length<25||reviewed)return;
    const timer=setTimeout(()=>void assessDraft(),1100);
    return ()=>{clearTimeout(timer);controller.current?.abort();};
  },[signature,auto,walkthrough,sample,live.record,reviewed]);
  function trySample(l:ReportLanguage,content:string=languageSamples[l]){
    const area='village-165576';
    setReportLanguage(l);setText(content);setLocationId(area);setLocation('');setSample(true);setReview(null);setAnswers([]);setAnswer('');
    void assessDraft(content,area,'',[],l);
  }
  function respond(value:string){
    const question=reviewed?.result.question;
    if(!question||!value.trim()||answers.length>=3)return;
    const next=[...answers,{key:question.key,value:value.trim()}];setAnswers(next);setAnswer('');
    void assessDraft(text,locationId,location,next);
  }
  const [photo, setPhoto] = useState<string | null>(null);
  const [shareLocal,setShareLocal]=useState(false);
  useEffect(()=>{if(live.record)setShareLocal(false);},[live.record]);
  const [channel, setChannel] = useState<Channel>('text');
  const [phase, setPhase] = useState<'form' | 'processing' | 'done'>('form');
  const [step, setStep] = useState(0);
  const [result, setResult] = useState<{ complaintId: string; analysis: Analysis } | null>(null);
  const [listening, setListening] = useState(false);
  const [voiceSim, setVoiceSim] = useState(false);
  const recRef = useRef<SR | null>(null);
  const t = T[lang];

  const SpeechRec = (window as unknown as { SpeechRecognition?: new () => SR; webkitSpeechRecognition?: new () => SR }).SpeechRecognition
    ?? (window as unknown as { webkitSpeechRecognition?: new () => SR }).webkitSpeechRecognition;

  useEffect(() => () => recRef.current?.stop(), []);

  useEffect(()=>{
    if(walkthrough||mode!=='voice'||live.ticket)return;
    const id=window.setTimeout(()=>{if(takeVoiceEntry())dictate();},0);
    return ()=>window.clearTimeout(id);
  },[mode,walkthrough,live.ticket]); // eslint-disable-line react-hooks/exhaustive-deps

  function loadSample(i: number) {
    const s = SAMPLE_COMPLAINTS[i];
    setLocalLang(s.lang); setText(s.text); setChannel('text');
    const p = placeById(s.placeId);
    if (p) setLocation(`${p.village}, ${p.block}, ${p.district}`);
  }

  function playSampleVoice() {
    // Simulated: types out a pre-written transcript. No audio is recorded or transcribed.
    const sample = SAMPLE_COMPLAINTS[lang === 'hi' ? 0 : 1].text;
    setVoiceSim(true); setChannel('voice'); setText('');
    const words = sample.split(' ');
    let i = 0;
    const iv = setInterval(() => {
      i++;
      setText(words.slice(0, i).join(' '));
      if (i >= words.length) { clearInterval(iv); setVoiceSim(false); }
    }, 70);
  }

  function dictate() {
    if (!SpeechRec) {setVoiceStatus('Voice recognition is unavailable in this browser. Type your report below.');document.getElementById('complaint')?.focus();return;}
    if (listening) { recRef.current?.stop(); return; }
    try {
      const rec = new SpeechRec();
      rec.lang = (walkthrough?lang:reportLanguage) === 'en' ? 'en-IN' : 'hi-IN';
      rec.interimResults = true; rec.continuous = false;
      rec.onresult = (e) => {
        const transcript = Array.from(e.results).map((r) => r[0].transcript).join(' ');
        setTranscript(transcript.slice(0,4000));setVoiceMethod('dictation');
        setText([text.trim(),transcript].filter(Boolean).join(' ').slice(0,4000)); setChannel('voice');
      };
      rec.onerror = () => { setListening(false);setVoiceStatus('Microphone access failed. Check your microphone permission or type below.'); toast({ tone: 'error', text: 'Microphone unavailable here. Type your report below.' }); };
      rec.onend = () => {setListening(false);setVoiceStatus(v=>v.startsWith('Listening')?'Dictation ended. Check the text or type below.':v);};
      recRef.current = rec; rec.start(); setListening(true);setVoiceStatus('Listening. Speak clearly, then check the transcript.');
    } catch {
      toast({ tone: 'error', text: 'Browser dictation could not start. Type your report below.' });
    }
  }

  function register(ticket?:Ticket){
    if(shareLocal&&!locationId){
      setShowLocation(true);setPreviewError('Choose the administrative area to notify its subscribers.');
      document.getElementById('lgd-location')?.focus();return;
    }
    return live.submit({text:text.trim()||(attachment?'Photograph submitted for infrastructure review.':''),location:location.trim(),location_id:locationId||null,share_local_issue:shareLocal,
      emergency:mode==='emergency',answers,preferred_language:reportLanguage,
      source:{method:recording?'recording':channel==='voice'?voiceMethod:'text',original_transcript:transcript||null,
        location_source:pinSource||(location.trim()||locationId?'manual':'unspecified')}},
      ticket,attachment||recording?async()=>({
        photo:attachment?await readPhoto(attachment,12):undefined,
        recording:recording?{mime:recording.type.split(';')[0],content:await readPhoto(recording)}:undefined,
      }):undefined);
  }
  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!walkthrough) {
      if(!reviewed&&(!live.ticket||sample)){await assessDraft();return;}
      if(!sample&&text.trim())await register(reviewed?.ticket);
      return;
    }
    if (text.trim().length < 12) { toast({ tone: 'error', text: 'Describe the problem in at least a few words.' }); return; }
    setPhase('processing'); setStep(0);
    const res = await submit({ text: text.trim(), language: lang, locationText: location, channel: photo ? 'photo' : channel, hasPhoto: !!photo });
    setResult(res);
    // Steps are revealed one by one so each result can be read; the analysis itself is already complete.
    for (let i = 1; i <= STEPS.length; i++) {
      await new Promise((r) => setTimeout(r, 520));
      setStep(i);
    }
    setPhase('done');
  }

  const a = result?.analysis;
  const stepDetail = (i: number): React.ReactNode => {
    if (!a) return null;
    switch (i) {
      case 0: return <>{a.language === 'hi' ? 'Hindi' : 'English'} detected. <span className="text-ink">{a.complaint_summary}</span></>;
      case 1: return <>{CATEGORY_LABEL[a.issue_category].en}{a.concepts.includes('transformer') ? ', transformer' : ''}. {PRIORITY_META[a.urgency].label}: {a.urgency_reasons.join(' ')}</>;
      case 2: return <>{a.location.label} <span className="text-faint">(match {a.location.matchQuality}, approximate)</span></>;
      case 3: {
        const r = a.potential_related_incidents[0];
        return r ? <>{r.matches.length} possibly related reports, linked to <span className="text-ink font-medium">{r.incidentId}</span>. {a.near_misses.length} considered and set aside.</> : <>No related reports found nearby.</>;
      }
      case 4: return <>{a.department_recommendation}, {a.routing_desk}. Score {a.routing_confidence.toFixed(2)}, {a.human_review_required ? 'sent to human review.' : `above the review threshold of ${REVIEW_THRESHOLD}.`}</>;
    }
  };

  const choosePhoto=(file?:File)=>{
    if(file&&(!['image/jpeg','image/png'].includes(file.type)||file.size>12*1024*1024)){
      setAttachment(null);setCaptureName('Choose a JPEG or PNG up to 12 MiB.');return;
    }
    setAttachment(file||null);setCaptureName(file?.name||'');
  };
  const photoOptions=<div id="photo-options" tabIndex={-1} className="capture-box mobile-photo-intake">
                <label className="camera-action"><Camera aria-hidden/><strong>{lang==='hi'?'फ़ोटो लें':'Take a photograph'}</strong>
                  <span>{lang==='hi'?'कैमरा खोलें':'Open camera'}</span>
                  <input className="sr-only" type="file" accept="image/jpeg,image/png" capture="environment" onChange={e=>{choosePhoto(e.target.files?.[0]);e.target.value='';}}/></label>
                <div className="intake-actions"><label><ImagePlus aria-hidden/>{attachment?(lang==='hi'?'फ़ोटो बदलें':'Replace photo'):(lang==='hi'?'फ़ोटो अपलोड करें':'Upload photo')}
                  <input className="sr-only" aria-label="Upload photo" type="file" accept="image/jpeg,image/png" onChange={e=>{choosePhoto(e.target.files?.[0]);e.target.value='';}}/></label>
                  <button id="voice-report" type="button" aria-pressed={listening} onClick={dictate}><Mic aria-hidden/>{listening?'Stop dictation':lang==='hi'?'बोलकर शिकायत लिखें':'Speak to TRIVENI'}</button>
                  <button type="button" onClick={()=>document.getElementById('complaint')?.focus()}>{lang==='hi'?'समस्या लिखें':'Describe the issue'}</button></div>
                {voiceStatus&&<p role="status">{voiceStatus}</p>}
                {presentation&&!workspaceSession.getItem('triveni-citizen-session')&&<p><a className="review-link" href="#profile">Sign in to your presentation citizen account to submit and get updates</a></p>}
                {attachment&&<><img ref={previewImage} className="max-h-48 rounded" alt="Selected complaint photo"/>
                  <button type="button" className="quiet-btn" onClick={()=>choosePhoto()}>Remove photo</button></>}
                {captureName&&<small role="status">{captureName}</small>}
                {!!workspaceSession.getItem('triveni-citizen-session')&&mode!=='emergency'&&<label className="local-consent"><input type="checkbox" checked={shareLocal} onChange={e=>setShareLocal(e.target.checked)}/>{lang==='hi'?'पड़ोसियों से इस सार्वजनिक समस्या पर जानकारी माँगें':'Invite local observations about this public infrastructure issue'}</label>}
                {shareLocal&&<small>{lang==='hi'?'केवल क्षेत्र और श्रेणी साझा होगी। फ़ोटो की पहले अधिकारी समीक्षा करेंगे।':'Neighbors see the general locality and category. An officer must review the photo before sharing it.'}</small>}
                {attachment&&!live.record&&<button type="button" disabled={live.busy||checking} className="primary-link" onClick={()=>void register(reviewed?.ticket)}>{lang==='hi'?'फ़ोटो सहित अभी दर्ज करें':'Submit photo report now'}</button>}
                {live.progress!==null&&<label>Photo upload <progress max={100} value={live.progress}/> {live.progress}%</label>}</div>;
  return (
    <div className="report-page mx-auto max-w-[1280px] px-4 sm:px-6 py-8 grid lg:grid-cols-12 gap-6">
      <form onSubmit={onSubmit} className="lg:col-span-7" aria-label="Complaint form">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 lang={lang} className="font-display text-[28px] font-semibold leading-tight">{t.title}</h1>
            <p lang={lang} className="mt-2 text-[15px] text-muted max-w-xl">{t.sub}</p>
          </div>
          {walkthrough && <div role="radiogroup" aria-label="Language" className="inline-flex rounded-[6px] border border-line-strong p-0.5 bg-surface">
            {(['hi', 'en'] as Lang[]).map((l) => (
              <button key={l} type="button" role="radio" aria-checked={lang === l} onClick={() => setLocalLang(l)}
                className={cx('px-3 h-8 rounded-[4px] text-[14px]', lang === l ? 'bg-indigo text-white' : 'text-muted hover:text-ink')}>
                {l === 'hi' ? 'हिन्दी' : 'English'}
              </button>
            ))}
          </div>}
        </div>

        {!walkthrough&&!live.record&&<fieldset className="mt-3" disabled={live.busy}>{photoOptions}</fieldset>}
        <fieldset disabled={checking||phase !== 'form' || (!walkthrough && (live.busy || !!live.record))} className="mt-7 space-y-5">
          {!walkthrough&&mode==='emergency'&&<div className="service-card emergency-card"><strong>Emergency report · आपात रिपोर्ट</strong><a href="tel:112">Immediate danger? Call 112</a><p>An officer will review the report. TRIVENI cannot confirm emergency assistance.</p></div>}

          {!walkthrough&&mode?.startsWith('service-')&&<p className="service-card">Reporting a {mode.slice(8).replaceAll('_',' ')} service issue. Describe what happened and give the incident location.</p>}


          <div>
            <div className="flex items-center justify-between mb-2">
              <label htmlFor="complaint" lang={lang} className="text-[14px] font-medium">{t.complaint}</label>
              <div className="flex items-center gap-1.5">
                {walkthrough && <Button type="button" size="sm" variant="ghost" onClick={playSampleVoice} disabled={voiceSim}>
                  <Waves className="size-3.5" aria-hidden /> <span lang={lang}>{t.voice}</span>
                </Button>}
                {walkthrough && SpeechRec && (
                  <Button type="button" size="sm" variant={listening ? 'danger' : 'ghost'} onClick={dictate} aria-pressed={listening}>
                    {listening ? <Square className="size-3.5" aria-hidden /> : <Mic className="size-3.5" aria-hidden />}
                    <span lang={lang}>{listening ? 'Stop' : t.dictate}</span>
                  </Button>
                )}
              </div>
            </div>
            {!walkthrough&&<details className="my-2" open={mode==='voice'||undefined}><summary>Record or upload audio for transcription</summary><AudioCapture onText={v=>{setTranscript(v);setText(v);setChannel('voice');setVoiceMethod('recording');}}
              onAttach={clip=>setRecording(new File([clip],'Original recording',{type:clip.type}))}/>
              {recording&&<p role="status">Original recording selected for the private case file. <button type="button" onClick={()=>setRecording(null)}>Remove recording</button></p>}</details>}
            <textarea id="complaint" required maxLength={4000} lang={lang} value={text} onChange={(e) => { setText(e.target.value); setChannel('text'); }} rows={6}
              className={cx('field resize-y text-[17px] leading-[1.75] min-h-[168px]', lang === 'hi' && 'hi')} />
            {(voiceSim || channel === 'voice') && (
              <p className="mt-1.5 text-[12.5px] text-saffron flex items-center gap-1.5">
                <Waves className="size-3.5" aria-hidden />
                {voiceSim ? 'Playing sample voice note. Transcript is pre-written (simulated).' : 'Text came from a voice note. Please check the transcript before submitting.'}
              </p>
            )}
            {walkthrough && <div className="mt-3 flex flex-wrap items-center gap-2">
              <span lang={lang} className="text-[13px] text-muted mr-1">{t.samples}</span>
              {SAMPLE_COMPLAINTS.map((s, i) => (
                <button key={i} type="button" onClick={() => loadSample(i)}
                  className="text-[13px] h-7 px-2.5 rounded-[6px] border border-line bg-surface hover:border-ink/30 text-ink/80">
                  {s.label} <span className="text-faint">{s.lang === 'hi' ? 'हिन्दी' : 'EN'}</span>
                </button>
              ))}
            </div>}
          </div>

          {!walkthrough&&!live.record&&<div className="intake-languages"><label>{lang==='hi'?'शिकायत की भाषा':'Report language'}<select className="field" value={reportLanguage} onChange={e=>setReportLanguage(e.target.value as ReportLanguage)}>{Object.entries(languageOptions).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select></label>
          <details><summary>Try in your language · अपनी भाषा में आज़माएँ</summary><p>Fictional water report and village. Preview it with the shared assessment engine.</p><div className="context-tabs">{Object.entries(languageOptions).map(([id,name])=><button type="button" key={id} onClick={()=>trySample(id as ReportLanguage)}>{name}</button>)}</div><div className="context-tabs"><button type="button" onClick={()=>trySample('hi','हमारे मोहल्ले में पानी की पाइपलाइन टूट गई है।')}>हिन्दी · पाइपलाइन</button><button type="button" onClick={()=>trySample('hinglish','Hamare area mein streetlight aur road dono kharab hain.')}>Hinglish · two issues</button></div></details>
          {sample&&<button type="button" className="quiet-btn" onClick={()=>{setSample(false);setReview(null);setText('');setLocation('');setLocationId('');}}>Exit example</button>}<small>Previews are private and available for 24 hours. Regional speech recognition depends on your device and provider. Check the editable transcript.</small> <a href="#janvaani">Telephone and WhatsApp assistance</a></div>}
        {!walkthrough&&!live.record&&<ol className="intake-steps" aria-label="Reporting steps">{(lang==='hi'?['अपनी समस्या बताएं','स्थान की पुष्टि','आकलन देखें','दर्ज करें और स्थिति देखें']:['Tell us your problem','Confirm the location','Review the assessment','Register and track']).map((title,i)=><li key={title} aria-current={(reviewed?2:text.trim()?1:0)===i?'step':undefined}>{i+1}. {title}</li>)}</ol>}
          {!walkthrough&&(locationVisible?<h2 className="intake-section-label">{lang==='hi'?'घटना का स्थान':'Confirm the incident location'}</h2>:<button type="button" aria-expanded={false} aria-controls="intake-location" className="quiet-btn" onClick={()=>setShowLocation(true)}>{lang==='hi'?'पहले स्थान दर्ज करें':'Enter the location first'}</button>)}
          <div id="intake-location" hidden={!locationVisible} className={locationVisible?'grid sm:grid-cols-2 gap-4':'hidden'}>
            <div>
              <label htmlFor="loc" lang={lang} className="text-[14px] font-medium block mb-2">{t.location}</label>
              <div className="relative">
                <MapPin className="size-4 text-muted absolute left-2.5 top-1/2 -translate-y-1/2" aria-hidden />
                <input id="loc" value={location} maxLength={300} onChange={(e) => {setLocation(e.target.value);setPinSource('');}} className="field pl-8" />
              </div>
              {!walkthrough&&<><Button type="button" size="sm" onClick={()=>{
                if(!navigator.geolocation){setGpsStatus('GPS unavailable. Enter your address or landmark.');return;}
                setGpsStatus('Waiting for location permission…');
                navigator.geolocation.getCurrentPosition(p=>{
                  const radius=Number.isFinite(p.coords.accuracy)?' (reported accuracy ±'+Math.ceil(p.coords.accuracy)+' m)':'';
                  const coord='GPS '+p.coords.latitude.toFixed(5)+', '+p.coords.longitude.toFixed(5)+radius;
                  setDevicePosition(coord);setGpsStatus('Device position found. Confirm only if the incident is here.');
                },()=>setGpsStatus('Location unavailable. Enter your address or landmark.'),{timeout:8000});
              }}>Use my GPS location</Button><p aria-live="polite">{gpsStatus}</p>{devicePosition&&<Button type="button" size="sm" onClick={()=>{applyPin(devicePosition,'device_confirmed');setDevicePosition('');}}>Use device position as incident site</Button>}<IncidentPin onApply={applyPin}/></>}

              {walkthrough && <p className="mt-1.5 text-[12px] text-faint">Demo places are fictional villages in real districts.</p>}
            </div>
            {walkthrough ? <div>
              <span lang={lang} className="text-[14px] font-medium block mb-2">{t.photo}</span>
              {photo ? (
                <div className="flex items-center gap-3 border border-line rounded-[6px] p-1.5 bg-surface">
                  <img src={photo} alt="Attached evidence" className="size-12 object-cover rounded-[4px]" />
                  <span className="text-[12.5px] text-muted flex-1">Attached as evidence. Image analysis is not active in this demo.</span>
                  <button type="button" onClick={() => setPhoto(null)} className="p-1.5 text-muted hover:text-alarm" aria-label="Remove photo"><Trash2 className="size-4" /></button>
                </div>
              ) : (
                <label className="flex items-center gap-2 h-[42px] px-3 border border-dashed border-line-strong rounded-[6px] bg-surface text-[14px] text-muted hover:border-ink/40 cursor-pointer focus-within:outline focus-within:outline-2 focus-within:outline-indigo-2">
                  <ImagePlus className="size-4" aria-hidden /> Choose image
                  <input type="file" accept="image/*" className="sr-only" onChange={(e) => {
                    const f = e.target.files?.[0]; if (!f) return;
                    const r = new FileReader(); r.onload = () => setPhoto(String(r.result)); r.readAsDataURL(f);
                  }} />
                </label>
              )}
            </div> : <div><label htmlFor="lgd-location">Administrative area (optional)</label>
              <select id="lgd-location" className="field mt-2" value={locationId} onChange={e => setLocationId(e.target.value)}>
                <option value="">Unknown / outside subset</option>
                {lgd.entities.filter(p => ['village','district','block','municipal_corporation'].includes(p.kind)).map(p =>
                  <option key={p.id} value={p.id}>{p.name} · {p.kind.replaceAll('_',' ')} · {p.lgd_code}</option>)}
              </select></div>}
          </div>

          {!walkthrough&&!sample&&!live.record&&<label><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/> Assess after I pause typing</label>}
          {!walkthrough&&reviewed&&!live.record&&<section tabIndex={-1} id="intake-assessment" className="service-card" aria-live="polite"><h2>{lang==='hi'?'शिकायत का आकलन':'Review the assessment'}</h2><p>{reviewed.result.decision.summary}</p>
          <p>{reviewed.result.decision.category} · {severityNames[reviewed.result.decision.urgency]} · {departmentName(reviewed.result.decision.suggested_department)}</p>
          {reviewed.result.proposed_tickets?.length>0&&<p>Separate department tickets · {reviewed.result.proposed_tickets.map(human).join(' · ')}</p>}
          <p>{reviewed.result.fallback?'Limited rules fallback · officer review available':'Provider-assisted assessment · subject to officer review'}</p><details><summary>{lang==='hi'?'भाषा, स्थान और साक्ष्य':'Language, location and evidence'}</summary>
          <p>{languageOptions[reviewed.result.decision.language]||'Language uncertain'} · {lgd.entities.find(p=>p.id===reviewed.result.decision.location)?.name||location||'Location needs confirmation'}</p>
          <p>Normalized report · {reviewed.result.normalized}</p><p>Reported duration · {reviewed.result.reported_duration??'Unknown'}</p>{reviewed.result.possible_related&&<p>Possible related report. An officer will review the connection.</p>}<p>People reported affected · {reviewed.result.reported_people??'Unknown'}</p>
          {reviewed.result.decision.emergency_indicators?.map(v=><p key={v}>Reported hazard · {human(v)}</p>)}
          {reviewed.result.decision.evidence?.map((v,i)=><p key={i}>Report evidence · {v}</p>)}
          {reviewed.result.decision.uncertainty?.map(v=><p key={v}>Officer review · {human(v)}</p>)}</details>
          {reviewed.result.decision.missing_information?.length?<p>Clarification · {reviewed.result.decision.missing_information.join(', ').replaceAll('_',' ')}</p>:null}
          {reviewed.result.decision.urgency==='P1'&&<a className="primary-link" href="tel:112">Immediate danger? Call 112</a>}
          {'speechSynthesis' in window&&<button type="button" className="quiet-btn" onClick={()=>speak(reviewed.result.decision.summary||text)}>Read assessment aloud</button>}
          {!sample&&reviewed.result.question&&<div className="v-inset"><label>{reviewed.result.question.text}<input className="field" maxLength={240} value={answer} onChange={e=>setAnswer(e.target.value)}/></label>
            <button type="button" disabled={!answer.trim()} onClick={()=>respond(answer)}>Add answer</button> · <button type="button" onClick={()=>respond('unknown')}>I don’t know</button>
            <details><summary>Speak an answer</summary><AudioCapture onText={setAnswer}/></details></div>}
          {!!answers.length&&<details><summary>Review clarification answers</summary>{answers.map(a=><p key={a.key}>{a.key} · {a.value}</p>)}<button type="button" onClick={()=>{setAnswers([]);setAnswer('');void assessDraft(text,locationId,location,[]);}}>Edit answers</button></details>}
          {sample&&<button type="button" className="quiet-btn" onClick={()=>{setSample(false);setReview(null);setText('');setLocation('');setLocationId('');}}>Start my own report</button>}</section>}
          {!walkthrough&&!sample&&!reviewed&&!live.record&&<p className="text-sm text-muted">{lang==='hi'?'आकलन के लिए विवरण और चुना हुआ स्थान भेजें। जानकारी जाँचने के बाद ही शिकायत दर्ज होगी।':'Review sends your description and chosen area for assessment. You can edit both before registering.'}</p>}
          {previewError&&<p role="alert">{previewError} <button type="button" onClick={()=>void assessDraft()}>Retry assessment</button>{!sample&&<button type="button" onClick={()=>void register()}>Register for officer review</button>}</p>}
          <div className="flex flex-wrap items-center gap-3 pt-2">
            <Button type="submit" disabled={(sample&&!!reviewed)||checking} variant="primary" size="lg">
              {phase === 'processing' ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null}
              <span lang={lang}>{checking?'Assessing…':walkthrough||reviewed||live.ticket?t.submit:lang==='hi'?'आकलन देखें':'Review the assessment'}</span>
            </Button>
            <span className="text-[13px] text-faint">{walkthrough ? 'Simulated submission in this browser.' : 'Use synthetic reports in this demo. For emergency assistance, call 112.'}</span>
          </div>
        </fieldset>
      </form>

      {!walkthrough ? <aside className="lg:col-span-5 panel p-5 space-y-3 self-start" aria-live="polite">
        <h2 className="font-display font-semibold">{live.record ? 'Complaint received' : 'Complaint receipt'}</h2>
        {!sample&&<WhatsAppUpdates cid={live.record?.id} token={live.record?live.ticket?.token:undefined}/>}
        {live.record && <><div className="break-all">{live.record.id}</div>
          <p>{live.record.stage.replaceAll('_',' ')} {live.record.current?.urgency}</p>
          {(!live.record.current||live.record.stage==='processing')?<p role="status">Analysis pending</p>:
            <p role="status">{live.record.run_info?.photo_state==='provider_observed'
              ? (live.record.run_info.model_version==='Salesforce/blip-image-captioning-base'?'Offline AI photo analysis completed':'Live AI photo analysis completed')+' · '+live.record.run_info.model_version
              :live.record.run_info?.fallback?'Fallback analysis completed':live.record.run_info?.model_version?'Live AI analysis completed':'Assessment recorded'}
              {(['officer_review','provider_failed'].includes(live.record.run_info?.photo_state||'')||live.record.current?.observations?.includes('image inconclusive')||live.record.current?.uncertainty?.length)?' · Officer review required':''}</p>}
          {(live.record.safety.length > 0 || live.record.current?.urgency === 'P1') &&
            <p className="text-alarm">Possible immediate danger. <a className="underline" href="tel:112">Call 112 now</a></p>}
          {live.record.run_info?.fallback && <p>Limited rules fallback · {live.record.run_info.fallback.replaceAll('_',' ')}. {live.record.stage === 'reviewed' ? 'An officer reviewed this case.' : 'An officer can review this case.'}</p>}
          {live.record.current && <p>{human(live.record.current.category)} · {departmentName(live.record.current.suggested_department)}</p>}
          {live.record.current?.missing_information?.length ? <p>Information needed · {live.record.current.missing_information.join(', ').replaceAll('_',' ')}</p> : null}
        </>}
        {live.ticket && live.record && <><StatusAudio cid={live.record.id} headers={headersFor(live.ticket)}/><ReceiptAssessment ticket={live.ticket} revision={live.record.revision}/><p>{live.record.current?.summary}</p>
          {live.record.current?.clarification_question&&<p>{live.record.current.clarification_question}</p>}
          <p>Severity · {severityNames[live.record.current?.urgency||'']||'Awaiting assessment'}. Next · {live.record.stage==='recommended'?'The recommended desk reviews the report.':'An authorized officer reviews the report and confirms routing.'}</p>
          <nav className="context-tabs"><a href={'#messages/'+live.record.id}>Message department</a><a href={'#locations/'+live.record.id}>Incident map</a></nav>
          <a className="underline" href={'#history/'+live.record.id}>My complaints · Timeline and feedback</a>{live.record?.current?.urgency==='P1'&&<p><a href={'#messages/'+live.record.id+'/room'}>Open private RELAY consultation in this case</a></p>}
          <details><summary>Add evidence or photo</summary><EvidenceForm path={pathFor(live.ticket)} headers={headersFor(live.ticket)} done={async()=>toast({tone:'success',text:'Evidence saved to your case timeline.'})}/></details></>}
        {!live.record && <><p>After the server saves your report, your case ID appears here. You can then attach a photo or written evidence.</p>
          <label><input type="checkbox" checked={keepDraft} onChange={e=>setKeepDraft(e.target.checked)}/> Save my unsent text in this tab for recovery</label></>}
        {live.error && <div role="alert"><strong>{live.record?'Case saved · update interrupted':'Submission unconfirmed'}</strong><p>{live.error}</p><p>Reconnect and retry with this receipt. For routine assistance call <a href="tel:1076">1076</a>.</p></div>}
        {live.busy && <p>{live.record?'Complaint received — processing assessment.':'Saving your report…'}</p>}
        {live.ticket && <div className="flex flex-wrap gap-2">
          <Button disabled={live.busy} onClick={live.refresh}>Refresh receipt</Button>
          {live.record && ['received','processing','fallback_review'].includes(live.record.stage) && <Button disabled={live.busy} onClick={live.retry}>Retry analysis</Button>}
          {live.record && <Button disabled={live.busy} onClick={() => {live.clear();setShareLocal(false);cache.current.clear();setChannel('text');setRecording(null);setTranscript('');setPinSource('');setDevicePosition('');setReview(null);setAnswers([]);setAnswer('');setPreviewError('');attempt.current=null;setText('');setLocation('');setLocationId('');setShowLocation(false);setAttachment(null);setCaptureName('');setGpsStatus('');}}>New report</Button>}
        </div>}
      </aside> : <aside className="lg:col-span-5" aria-live="polite">
        <div className="panel p-5 sm:p-6 lg:sticky lg:top-24">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-[16px] font-semibold">{phase === 'form' ? 'What happens next' : phase === 'processing' ? 'Analysing your complaint' : 'Analysis complete'}</h2>
            {a && <Badge tone={a.engine === 'llm' ? 'indigo' : 'neutral'}>{a.engine === 'llm' ? 'LLM extraction' : 'Demo rule pipeline'}</Badge>}
          </div>
          <ol className="mt-5 space-y-0">
            {STEPS.map((s, i) => {
              const state = phase === 'form' ? 'idle' : step > i ? 'done' : step === i ? 'active' : 'waiting';
              return (
                <li key={s} className="relative pl-9 pb-5 last:pb-0">
                  {i < STEPS.length - 1 && <span className={cx('absolute left-[11px] top-6 bottom-0 w-px', state === 'done' ? 'bg-indigo/40' : 'bg-line')} aria-hidden />}
                  <span className={cx('absolute left-0 top-0.5 size-[23px] rounded-full grid place-items-center text-[12px] font-semibold num border',
                    state === 'done' ? 'bg-indigo border-indigo text-white' : state === 'active' ? 'border-indigo text-indigo bg-indigo-wash' : 'border-line-strong text-faint bg-surface')}>
                    {state === 'done' ? <Check className="size-3.5" aria-hidden /> : state === 'active' ? <span className="size-1.5 rounded-full bg-indigo pulse-dot" /> : i + 1}
                  </span>
                  <div className={cx('text-[14.5px]', state === 'waiting' || state === 'idle' ? 'text-muted' : 'text-ink font-medium')}>{s}</div>
                  {state === 'done' && <div className="fade-in mt-1 text-[13.5px] text-muted leading-relaxed">{stepDetail(i)}</div>}
                </li>
              );
            })}
          </ol>
          {phase === 'form' && (
            <p className="mt-5 text-[13px] text-faint border-t hairline pt-4">
              The fictional walkthrough uses the original browser rules. Citizen intake uses the backend safety engine.
            </p>
          )}
          {phase === 'done' && result && (
            <div className="fade-in mt-6 border-t hairline pt-5 flex flex-wrap gap-2">
              <Button variant="primary" onClick={() => navigate(`/intelligence/${result.complaintId}`)}>
                Open case intelligence <ChevronRight className="size-4" aria-hidden />
              </Button>
              <Button variant="ghost" onClick={() => { setPhase('form'); setResult(null); setStep(0); }}>Report another issue</Button>
            </div>
          )}
        </div>
      </aside>}
    </div>
  );
}
