import { useEffect, useRef, useState } from 'react';
import { Headphones, Mic, Phone, Send, Square, Volume2 } from 'lucide-react';
import { api, request, remember, type Ticket } from '../lib/live';
import { useTask } from '../lib/workflow';
export function speak(text: string) {
  if (!window.speechSynthesis) throw Error('Spoken playback is unavailable on this device.');
  speechSynthesis.cancel();
  const line = new SpeechSynthesisUtterance(text);
  line.lang = /[\u0900-\u097f]/.test(text) ? 'hi-IN' : 'en-IN';
  speechSynthesis.speak(line);
}
export function AudioCapture({ onText,onAttach }: { onText?: (t: string) => void;onAttach?:(clip:Blob)=>void }) {
  const [clip, setClip] = useState<Blob | null>(null),
    [href, setHref] = useState(''),
    [running, setRunning] = useState(false),
    [consent, setConsent] = useState(false);
  const rec = useRef<MediaRecorder | null>(null),
    stream = useRef<MediaStream | null>(null),
    timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined),
    task = useTask();
  useEffect(() => {
    if (!clip) {
      setHref('');
      return;
    }
    const url = URL.createObjectURL(clip);
    setHref(url);
    return () => URL.revokeObjectURL(url);
  }, [clip]);
  useEffect(
    () => () => {
      clearTimeout(timer.current);
      if (rec.current) {
        rec.current.onstop = null;
        if (rec.current.state !== 'inactive') rec.current.stop();
      }
      stream.current?.getTracks().forEach((t) => t.stop());
    },
    [],
  );
  async function record() {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
      throw Error('Recording unavailable. Upload a short audio clip or type the report.');
    const s = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.current = s;
    const recorder = new MediaRecorder(s);
    rec.current = recorder;
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => {
      if (e.data.size) chunks.push(e.data);
    };
    recorder.onstop = () => {
      clearTimeout(timer.current);
      setClip(new Blob(chunks, { type: recorder.mimeType }));
      s.getTracks().forEach((t) => t.stop());
      setRunning(false);
    };
    recorder.start();
    setRunning(true);
    timer.current = setTimeout(() => {
      if (recorder.state !== 'inactive') recorder.stop();
    }, 45000);
  }
  async function transcribe() {
    if (!clip || !consent) return;
    if (clip.size > 2_000_000) throw Error('Select an audio clip up to 2 MB.');
    const r = await fetch(api + '/janvaani/transcribe', {
      method: 'POST',
      headers: { 'Content-Type': clip.type },
      body: clip,
      signal: AbortSignal.timeout(25000),
    });
    const data = await r.json();
    if (!r.ok) throw Error(data.detail || 'Transcription unavailable.');
    onText?.(data.text);
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="quiet-btn"
          disabled={task.busy}
          onClick={() => (running ? rec.current?.stop() : void task.run(record))}
        >
          {running ? <Square size={15} /> : <Mic size={15} />} {running ? 'Stop recording' : 'Record audio'}
        </button>
        <label>
          Or upload an audio clip
          <input
            type="file"
            accept="audio/*"
            className="field"
            onChange={(e) => {
              setClip(e.target.files?.[0] || null);
              setConsent(false);
            }}
          />
        </label>
      </div>
      {href && (
        <>
          <audio controls src={href} />
          {onAttach&&<button type="button" className="quiet-btn" onClick={()=>clip&&onAttach(clip)}>Attach recording</button>}{onText&&<>
          <label>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} /> Send
            this clip to the configured transcription provider.
          </label>
          <button
            type="button"
            className="quiet-btn"
            disabled={!consent || task.busy}
            onClick={() => void task.run(transcribe)}
          >
            Transcribe recording
          </button></>}
        </>
      )}
      {task.error && <p role="alert">{task.error}</p>}
    </div>
  );
}
type Reply = { reply: string; state: string; case_id: string | null };
type ChannelUpdate={event:string;state:string;created:number};
type Services={mode:string;open_url?:string;join_instruction?:string;telephone?:string};
export default function JanVaani({caseId,receipt,jury=false}:{caseId?:string;receipt?:string;jury?:boolean}) {
  const [updates,setUpdates]=useState<ChannelUpdate[]>([]);
  const [services,setServices]=useState<Services>({mode:'checking'});
  const [code,setCode]=useState(''),[claim,setClaim]=useState(''),[linked,setLinked]=useState(false),[enabled,setEnabled]=useState(false);
  const [refresh,reload]=useState(0),[linkedMessage,setLinkedMessage]=useState('');
  const serviceTask=useTask();
  const base='/janvaani/twilio',path=base+'/cases/'+caseId;
  const headers={'X-Case-Token':receipt||''};
  useEffect(()=>{let live=true;
    request<Services>(base+'/status',{}).then(x=>live&&setServices(x)).catch(()=>live&&setServices({mode:'unavailable'}));
    return()=>{live=false;};
  },[]);
  useEffect(()=>{let live=true;setCode('');setLinked(false);setEnabled(false);setUpdates([]);setLinkedMessage('');
    if(caseId&&receipt)request<{linked:boolean;enabled:boolean;updates?:ChannelUpdate[]}>(path+'/preferences',{'X-Case-Token':receipt})
      .then(v=>{if(live){setLinked(v.linked);setEnabled(v.enabled);setUpdates(v.updates||[]);}}).catch(()=>{});
    return()=>{live=false;};
  },[caseId,receipt,path,refresh]);
  const [channel, setChannel] = useState<'telephone' | 'whatsapp'>('telephone'),
    [msg, setMsg] = useState(''),
    [reply, setReply] = useState<Reply | null>(null);
  const task = useTask(),
    attempt = useRef('');
  useEffect(() => {
    setReply(null);
    setMsg('');
    attempt.current = '';
  }, [channel]);
  async function send(text: string) {
    const k = 'triveni-channel-exercise-key';
    let key = sessionStorage.getItem(k);
    if (!key) {
      key = crypto.randomUUID();
      sessionStorage.setItem(k, key);
    }
    attempt.current ||= crypto.randomUUID();
    const res = await request<Reply>(
      '/janvaani/exercise',
      { 'X-Case-Token': key },
      { channel, message: text, event_id: attempt.current },
    );
    setReply(res);
    setMsg('');
    attempt.current = '';
  }
  return (
    <aside className="channel-gateway" aria-label="JanVaani">
      <h2><Headphones size={20}/> JanVaani · जनवाणी</h2>
      <section className="channel-card"><h3>Report and Track on WhatsApp</h3>
        <p>Report in your language, answer follow-up questions and receive complaint updates.</p>
        {jury ? <p><strong>WhatsApp exercise only.</strong> This jury workspace keeps all messages local. <a href="https://triveni-production.up.railway.app/#janvaani">Open the hosted citizen portal</a> to check live availability.</p>
          : services.mode==='unconfigured' ? <p><strong>WhatsApp setup is incomplete.</strong> You can still <a href="#report">report the issue on the website</a>.</p>
          : <strong>Twilio WhatsApp · {services.mode}</strong>}
        {services.mode==='sandbox'&&<p>{services.join_instruction || 'The account owner must provide the join phrase from Twilio Sandbox settings.'}</p>}
        {services.open_url&&<><a className="quiet-btn" href={services.open_url} target="_blank" rel="noreferrer">Open WhatsApp</a>
          {caseId&&receipt&&<details><summary>Number verification and update preferences</summary>
            <p>{linked?'Number verified for this receipt.':'Verify the number from your own WhatsApp conversation.'}</p>
            {!linked&&<button disabled={serviceTask.busy} onClick={()=>void serviceTask.run(async()=>setCode((await request<{code:string}>(path+'/link',headers,{})).code))}>Connect WhatsApp number</button>}
            {code&&<p>Send <code>LINK {code}</code> to TRIVENI within ten minutes. <button onClick={()=>reload(n=>n+1)}>Check verification</button></p>}
            {linked&&<label><input type="checkbox" checked={enabled} disabled={serviceTask.busy} onChange={e=>{const next=e.target.checked;void serviceTask.run(async()=>{await request(path+'/preferences',headers,{enabled:next});setEnabled(next);});}}/> Receive updates for this complaint</label>}
          </details>}
          <details><summary>Open a WhatsApp complaint here</summary><p>Send WEB in the WhatsApp conversation where you registered the complaint.</p>
            <label>Private receipt code<input className="field" value={claim} onChange={e=>setClaim(e.target.value)} autoComplete="off"/></label>
            <button disabled={!claim.trim()||serviceTask.busy} onClick={()=>void serviceTask.run(async()=>{const ticket=await request<Ticket>(base+'/claim',{},{code:claim.trim()});remember(ticket);setClaim('');setLinkedMessage('Receipt added to My Complaints.');window.dispatchEvent(new Event('triveni-account'));location.hash='#messages/TC-'+ticket.request_id.replaceAll('-','');})}>Open complaint</button>
          </details></>}
        {updates.length>0&&<details><summary>WhatsApp update history</summary><ul>{updates.map((u,i)=><li key={i}>{u.event.replaceAll('_',' ')} · {u.state==='simulation_only'?'Demonstration only':u.state.replaceAll('_',' ')} · {new Date(u.created*1000).toLocaleString()}</li>)}</ul></details>}
        {serviceTask.error&&<p role="alert">{serviceTask.error}</p>}{linkedMessage&&<p role="status">{linkedMessage}</p>}
      </section>
      <section className="channel-card"><h3><Phone size={16}/> Report by Telephone</h3>
        {services.telephone?<a href={'tel:'+services.telephone}>Call the configured intake line</a>:<p>Live telephone intake is unconfigured. Try the keypad exercise below.</p>}
      </section>
      <section className="channel-card"><h3><Mic size={16}/> Speak to TRIVENI</h3>
        <p>Select your language, record or upload audio and review the transcript before submitting.</p>
        <a className="quiet-btn" href="#report/voice">Open voice reporting</a>
      </section>
      <a href="tel:112" className="quiet-btn">Immediate danger? Call 112</a>
      <details className="channel-card"><summary>Demo Channel Exercise</summary>
        <p>Fictional reports are saved in a separate exercise database. Use a sample location.</p>
        <label>
          Channel
          <select
            className="field"
            value={channel}
            onChange={(e) => setChannel(e.target.value as typeof channel)}
          >
            <option value="telephone">Telephone keypad and voice</option>
            <option value="whatsapp">WhatsApp conversation</option>
          </select>
        </label>
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            void task.run(() => send(msg));
          }}
        >
          <label>
            Your message
            <textarea
              className="field"
              required
              maxLength={4000}
              value={msg}
              onChange={(e) => {
                setMsg(e.target.value);
                attempt.current = '';
              }}
              placeholder="Describe a sample problem and landmark"
            />
          </label>
          <button className="primary-link" disabled={task.busy}>
            <Send size={15} />
            Send
          </button>
        </form>
        {reply && (
          <div className="panel p-4 space-y-2" role="status">
            <p>{reply.reply}</p>
            <button className="quiet-btn" onClick={() => void task.run(async () => speak(reply.reply))}>
              <Volume2 size={15} />
              Hear reply
            </button>{' '}
            {reply.state === 'confirm' && (
              <button
                className="quiet-btn"
                disabled={task.busy}
                onClick={() => void task.run(() => send('1'))}
              >
                1 · Confirm
              </button>
            )}{' '}
            {reply.case_id && (
              <button
                className="quiet-btn"
                disabled={task.busy}
                onClick={() => void task.run(() => send('2'))}
              >
                2 · Check status
              </button>
            )}
          </div>
        )}
        {task.error && <p role="alert">{task.error}</p>}
      </details>
    </aside>
  );
}
