import { useEffect, useRef, useState } from 'react';
import { Headphones, Mic, Phone, Send, Square, Volume2 } from 'lucide-react';
import { api, request } from '../lib/live';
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
export default function JanVaani() {
  const [providerMode,setProviderMode]=useState('checking');
  useEffect(()=>{let active=true;request<{mode:string}>('/janvaani/twilio/status',{}).then(x=>active&&setProviderMode(x.mode)).catch(()=>active&&setProviderMode('unavailable'));return()=>{active=false;};},[]);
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
    <div className="citizen-page">
      <div className="eyeline">
        <Headphones size={15} />
        Citizen services
      </div>
      <h1>JanVaani</h1>
      <p>Report by voice, telephone or WhatsApp.</p><p>Twilio WhatsApp · {providerMode}. {providerMode==='sandbox'?'Available to joined test participants.':providerMode==='production'?'Send UPDATES ON in your own conversation to receive case notices. Send STOP to opt out.':'The channel exercise below uses fictional messages.'}</p>
      <a href="tel:112" className="quiet-btn">
        <Phone size={15} />
        Immediate danger? Call 112
      </a>
      <section className="panel p-5 space-y-3">
        <h2>Try a channel exercise</h2>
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
      </section>
      <section className="panel p-5 space-y-3">
        <h2>Voice reporting</h2>
        <AudioCapture onText={setMsg} />
        <a href="#report/voice" className="quiet-btn">
          Open citizen report →
        </a>
      </section>
    </div>
  );
}
