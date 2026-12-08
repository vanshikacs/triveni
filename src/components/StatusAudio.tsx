import { useEffect, useRef, useState } from 'react';
import { AudioLines, Pause, Play, RotateCcw, Square } from 'lucide-react';
import { api, request } from '../lib/live';
import { useInterface } from '../lib/interface';

type Transcript = {
  transcript_hash: string;
  text: string;
  language: string;
  voice_source: 'provider' | 'local' | null;
};
type State = 'ready' | 'loading' | 'playing' | 'paused' | 'stopped' | 'finished' | 'unavailable';
let activePlayer: (() => void) | null = null;
export function stopSummaryAudio() {
  activePlayer?.();
}

export default function StatusAudio({
  cid,
  headers,
  messageId,
  brief = false,
}: {
  cid: string;
  headers: Record<string, string>;
  messageId?: number;
  brief?: boolean;
}) {
  const { locale } = useInterface();
  const [language, setLanguage] = useState(locale),
    [open, setOpen] = useState(false),
    [data, setData] = useState<Transcript | null>(null);
  const [state, status] = useState<State>('ready'),
    [notice, report] = useState(''),
    [attempt, retry] = useState(0);
  const [remoteConsent, consent] = useState(false);
  const media = useRef<HTMLAudioElement | null>(null),
    objectUrl = useRef(''),
    speech = useRef<SpeechSynthesisUtterance | null>(null);
  const version = useRef(0),
    controller = useRef<AbortController | null>(null);
  const path = '/cases/' + cid + '/spoken-status',
    auth = headers.Authorization,
    owner = headers['X-Case-Token'];
  const title = messageId
    ? 'Listen to update'
    : brief
      ? 'Listen to incident brief'
      : 'Listen to summary / शिकायत की स्थिति सुनें';
  const identity = useRef<(() => void) | null>(null);
  function stop() {
    version.current++;
    controller.current?.abort();
    if (media.current) {
      media.current.onended = null;
      media.current.onerror = null;
      media.current.pause();
      media.current = null;
    }
    if (objectUrl.current) {
      URL.revokeObjectURL(objectUrl.current);
      objectUrl.current = '';
    }
    if (speech.current) {
      speech.current.onend = null;
      speech.current.onerror = null;
      window.speechSynthesis?.cancel();
      speech.current = null;
    }
    if (activePlayer === identity.current) activePlayer = null;
  }
  useEffect(() => {
    let valid = true;
    stop();
    setData(null);
    report('');
    consent(false);
    if (open) {
      status('loading');
      request<Transcript>(
        path + '?language=' + language + (messageId ? '&message_id=' + messageId : ''),
        headers,
      )
        .then((d) => {
          if (valid) {
            setData(d);
            status('ready');
          }
        })
        .catch(() => {
          if (valid) {
            report('The latest record could not be loaded. Retry after reconnecting.');
            status('unavailable');
          }
        });
    }
    return () => {
      valid = false;
      stop();
    };
  }, [open, path, language, messageId, auth, owner, attempt]);
  function deviceVoice(lang: string) {
    if (!['en', 'hi', 'bho', 'awa'].includes(lang)) return undefined;
    return window.speechSynthesis
      ?.getVoices()
      .find((v) => v.localService && v.lang.toLowerCase().split(/[-_]/)[0] === lang);
  }
  async function play() {
    if (!data) return;
    activePlayer?.();
    stop();
    const run = version.current;
    identity.current = () => {
      stop();
      status('stopped');
    };
    activePlayer = identity.current;
    // Stop other HTML audio, including an attached voice reply.
    document.querySelectorAll('audio,video').forEach((el) => (el as HTMLMediaElement).pause());
    const end = () => {
      if (run === version.current) {
        status('finished');
        activePlayer = null;
      }
    };
    const fail = () => {
      if (run === version.current) {
        status('unavailable');
        report('Audio unavailable. Read the transcript below.');
      }
    };
    report('');
    status('loading');
    try {
      const fresh = await request<Transcript>(
        path + '?language=' + language + (messageId ? '&message_id=' + messageId : ''),
        headers,
      );
      if (run !== version.current) return;
      setData(fresh);
      if (fresh.voice_source && (fresh.voice_source === 'local' || remoteConsent)) {
        const abort = new AbortController();
        controller.current = abort;
        const timeout = window.setTimeout(() => abort.abort(), 18000);
        try {
          const response = await fetch(api + path, {
            method: 'POST',
            headers: { ...headers, 'Content-Type': 'application/json' },
            body: JSON.stringify({ language, message_id: messageId, transcript_hash: fresh.transcript_hash }),
            signal: abort.signal,
            cache: 'no-store',
          });
          if (response.status === 409) {
            status('unavailable');
            report('The record changed during playback preparation. Refresh the transcript.');
            return;
          }
          if (!response.ok) throw Error();
          const blob = await response.blob();
          if (run !== version.current) return;
          objectUrl.current = URL.createObjectURL(blob);
          const a = new Audio(objectUrl.current);
          media.current = a;
          a.onended = end;
          a.onerror = fail;
          await a.play();
          if (run === version.current) status('playing');
          return;
        } catch {
          if (run !== version.current) return;
          report('Server audio unavailable. Trying a device voice.');
        } finally {
          window.clearTimeout(timeout);
        }
      }
      const voice = deviceVoice(fresh.language);
      if (!voice) {
        fail();
        return;
      }
      const word = new SpeechSynthesisUtterance(fresh.text);
      word.voice = voice;
      word.lang = voice.lang;
      word.onend = end;
      word.onerror = fail;
      word.onstart = () => {
        if (run === version.current) status('playing');
      };
      speech.current = word;
      window.speechSynthesis.speak(word);
    } catch {
      fail();
    }
  }
  function pause() {
    if (media.current) media.current.pause();
    else window.speechSynthesis?.pause();
    status('paused');
  }
  function resume() {
    if (media.current)
      void media.current
        .play()
        .then(() => status('playing'))
        .catch(() => status('unavailable'));
    else {
      window.speechSynthesis?.resume();
      status('playing');
    }
  }
  return (
    <div className="case-audio">
      <button type="button" className="listen-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        <AudioLines size={17} />
        {title}
      </button>
      {open && (
        <section aria-label={title + ' controls'}>
          {!messageId && (
            <label>
              Language{' '}
              <select value={language} onChange={(e) => setLanguage(e.target.value as 'hi' | 'en')}>
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
              </select>
            </label>
          )}
          {data && (
            <p className="spoken-transcript" lang={data.language}>
              {data.text}
            </p>
          )}
          {data?.voice_source === 'provider' && (
            <label>
              <input type="checkbox" checked={remoteConsent} onChange={(e) => consent(e.target.checked)} />{' '}
              Allow the configured speech provider to read this transcript.
            </label>
          )}
          <div className="listen-actions">
            <button
              type="button"
              disabled={!data || state === 'playing' || state === 'loading'}
              onClick={() => (state === 'paused' ? resume() : void play())}
            >
              <Play size={15} />
              {state === 'paused' ? 'Resume' : 'Play'}
            </button>
            <button type="button" disabled={state !== 'playing'} onClick={pause}>
              <Pause size={15} />
              Pause
            </button>
            <button type="button" disabled={!data} onClick={() => void play()}>
              <RotateCcw size={15} />
              Replay
            </button>
            <button
              type="button"
              disabled={!data}
              onClick={() => {
                stop();
                status('stopped');
              }}
            >
              <Square size={14} />
              Stop
            </button>
          </div>
          <small role="status">
            {state} {notice}
          </small>
          {state === 'unavailable' && (
            <button type="button" onClick={() => retry((i) => i + 1)}>
              Refresh transcript
            </button>
          )}
        </section>
      )}
    </div>
  );
}
