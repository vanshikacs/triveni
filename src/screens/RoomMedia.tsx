import { useEffect, useRef, useState } from 'react';
import AgoraRTC, { type ILocalAudioTrack, type ILocalVideoTrack } from 'agora-rtc-sdk-ng';
import { request } from '../lib/live';
import { Button } from '../components/ui';

type Grant={app:string;channel:string;uid:number;token:string};
export default function RoomMedia({path,headers}:{path:string;headers:Record<string,string>}){
  const [client]=useState(()=>AgoraRTC.createClient({mode:'rtc',codec:'vp8'}));
  const [state,setState]=useState('CONNECTING'),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const [audio,setAudio]=useState(false),[video,setVideo]=useState(false);
  const [agent,setAgent]=useState('');
  async function interpreter(action:string){
    setBusy(true);setError('');
    try{const r=await request<{state:string}>(path+'/agent',headers,{action});setAgent(r.state);}
    catch(e){setError(e instanceof Error?e.message:'Interpreter unavailable. Use text.');}finally{setBusy(false);}
  }
  const mic=useRef<ILocalAudioTrack|null>(null),camera=useRef<ILocalVideoTrack|null>(null),panel=useRef<HTMLDivElement>(null),active=useRef(false);
  const h=useRef(headers);
  useEffect(()=>{h.current=headers;},[headers]);
  useEffect(()=>{
    let alive=true;active.current=true;
    const grant=()=>request<Grant>(path,h.current,{action:'media'});
    client.on('connection-state-change',s=>{if(alive)setState(s);});
    client.on('token-privilege-will-expire',async()=>{try{const g=await grant();if(alive)await client.renewToken(g.token);}catch{if(alive)setError('Media authorization expired. Reconnect or use text.');}});
    client.on('user-published',async(user,type)=>{try{await client.subscribe(user,type);if(!alive)return;
      if(type==='audio')user.audioTrack?.play();else if(type==='video'&&panel.current){
        const tile=document.createElement('div');tile.dataset.uid=String(user.uid);tile.style.height='170px';panel.current.appendChild(tile);user.videoTrack?.play(tile);
      }}catch{if(alive)setError('Remote media unavailable. Text remains available.');}});
    client.on('user-unpublished',(user,type)=>{if(type==='video')for(const tile of Array.from(panel.current?.children||[]))if((tile as HTMLElement).dataset.uid===String(user.uid))tile.remove();});
    void (async()=>{try{const g=await grant();if(!alive)return;await client.join(g.app,g.channel,g.token,g.uid);if(!alive)await client.leave();}
      catch{if(alive){setState('DISCONNECTED');setError('Could not join live media. Use the case text channel.');}}})();
    return ()=>{alive=false;active.current=false;client.removeAllListeners();mic.current?.close();camera.current?.close();void client.leave().catch(()=>{});};
  },[path,client]);
  async function toggle(kind:'audio'|'video'){
    setBusy(true);setError('');
    try{
      const ref=kind==='audio'?mic:camera;
      if(ref.current){await client.unpublish(ref.current);ref.current.close();ref.current=null;}
      else{const track=kind==='audio'?await AgoraRTC.createMicrophoneAudioTrack():await AgoraRTC.createCameraVideoTrack();
        if(!active.current){track.close();return;}
        try{await client.publish(track);}catch(e){track.close();throw e;}
        if(!active.current){track.close();return;}
        if(kind==='audio')mic.current=track as ILocalAudioTrack;else camera.current=track as ILocalVideoTrack;}
      setAudio(!!mic.current);setVideo(!!camera.current);
    }catch{setError('Device permission or media connection unavailable. You can continue by text.');}finally{setBusy(false);}
  }
  return <section><p>Agora RTC · {state}</p><div ref={panel}/>
    {state==='CONNECTED'&&<details><summary>Optional AI voice interpreter</summary><p>Share your own room audio with the configured Agora interpreter for up to two minutes.</p>
    <Button disabled={busy||!audio} onClick={()=>void interpreter('start')}>Share my audio with interpreter</Button>
    {agent&&<><p role="status">{agent}</p><Button disabled={busy} onClick={()=>void interpreter('status')}>Check interpreter status</Button><Button disabled={busy} onClick={()=>void interpreter('stop')}>Stop interpreter</Button></>}</details>}
    <div className="flex flex-wrap gap-2">
    <Button disabled={busy||state!=='CONNECTED'} onClick={()=>void toggle('audio')}>{audio?'Mute microphone':'Enable microphone'}</Button>
    <Button disabled={busy||state!=='CONNECTED'} onClick={()=>void toggle('video')}>{video?'Stop camera':'Share camera with room'}</Button></div>{error&&<p role="alert">{error}</p>}</section>;
}
