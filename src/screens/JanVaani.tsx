import { workspaceSession } from '../lib/workspace';
import { useEffect, useRef, useState } from 'react';
import { Headphones, Mic, Phone, Send, Square, Volume2 } from 'lucide-react';
import { api, request, remember, type Ticket } from '../lib/live';
import { useTask } from '../lib/workflow';
import WhatsAppUpdates from '../components/WhatsAppUpdates';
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
    [recordError,setRecordError] = useState(''),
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
    setRecordError('');setConsent(false);
    const s = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.current = s;
    let recorder: MediaRecorder;
    try { recorder = new MediaRecorder(s); }
    catch { s.getTracks().forEach(t=>t.stop()); throw Error('Recording could not start. Upload an audio file or type your report.'); }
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
    recorder.onerror=()=>{
      clearTimeout(timer.current);s.getTracks().forEach(t=>t.stop());setRunning(false);
      recorder.onstop=null;setRecordError('Recording failed. Check microphone permission and retry.');
    };
    try {recorder.start();}
    catch {s.getTracks().forEach(t=>t.stop());throw Error('Microphone recording could not start.');}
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
          {onAttach&&<button type="button" className="quiet-btn" onClick={()=>{if(clip&&clip.size<=2*1024*1024){onAttach(clip);setRecordError('');}else setRecordError('Select a recording up to 2 MiB.');}}>Attach recording</button>}{onText&&<>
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
      {(recordError||task.error) && <p role="alert">{recordError||task.error}</p>}
    </div>
  );
}
type Reply = { reply: string; state: string; case_id: string | null };
type Services={mode:string;open_url?:string;join_instruction?:string;telephone?:string};
export default function JanVaani({caseId,receipt,jury=false}:{caseId?:string;receipt?:string;jury?:boolean}) {
  const [services,setServices]=useState<Services>({mode:'checking'});
  const [claim,setClaim]=useState(''),[linkedMessage,setLinkedMessage]=useState('');
  const serviceTask=useTask();
  const base='/janvaani/twilio';
  useEffect(()=>{let live=true;
    request<Services>(base+'/status',{}).then(x=>live&&setServices(x)).catch(()=>live&&setServices({mode:'unavailable'}));
    return()=>{live=false;};
  },[]);
  useEffect(()=>{setClaim('');setLinkedMessage('');},[caseId,receipt]);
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
    let key = workspaceSession.getItem(k);
    if (!key) {
      key = crypto.randomUUID();
      workspaceSession.setItem(k, key);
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
          <details><summary>Open a WhatsApp complaint here</summary><p>Send WEB in the WhatsApp conversation where you registered the complaint.</p>
            <label>Private receipt code<input className="field" value={claim} onChange={e=>setClaim(e.target.value)} autoComplete="off"/></label>
            <button disabled={!claim.trim()||serviceTask.busy} onClick={()=>void serviceTask.run(async()=>{const ticket=await request<Ticket>(base+'/claim',{},{code:claim.trim()});remember(ticket);setClaim('');setLinkedMessage('Receipt added to My Complaints.');window.dispatchEvent(new Event('triveni-account'));location.hash='#messages/TC-'+ticket.request_id.replaceAll('-','');})}>Open complaint</button>
          </details></>}
        {caseId&&receipt&&<WhatsAppUpdates key={caseId} cid={caseId} token={receipt}/>}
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
