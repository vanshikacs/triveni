"""Optional offline formant voice for the fictional recording workspace."""
import ctypes as C
import io
import json
import os
from pathlib import Path
import sys
import wave

def render(text,language):
    import espeakng_loader as loader
    if language not in {"hi","en"}:raise ValueError("Unsupported recording language")
    lib=C.CDLL(loader.get_library_path())
    lib.espeak_Initialize.argtypes=[C.c_int,C.c_int,C.c_char_p,C.c_int]
    rate=lib.espeak_Initialize(2,0,os.fsencode(Path(loader.get_data_path()).parent),0)
    if rate<=0 or lib.espeak_SetVoiceByName(language.encode())!=0:raise RuntimeError("Voice unavailable")
    pcm=bytearray()
    callback=C.CFUNCTYPE(C.c_int,C.POINTER(C.c_short),C.c_int,C.c_void_p)
    @callback
    def receive(samples,count,events):
        if samples and count>0:pcm.extend(C.string_at(samples,count*2))
        return int(len(pcm)>10_000_000)
    lib.espeak_SetSynthCallback.argtypes=[callback]
    lib.espeak_SetSynthCallback(receive)
    lib.espeak_Synth.argtypes=[C.c_char_p,C.c_size_t,C.c_uint,C.c_int,C.c_uint,C.c_uint,C.c_void_p,C.c_void_p]
    payload=text[:2400].encode("utf8")
    if lib.espeak_Synth(payload,len(payload)+1,0,1,0,1,None,None)!=0 or not pcm:raise RuntimeError("Synthesis failed")
    output=io.BytesIO()
    with wave.open(output,"wb") as wav:
        wav.setparams((1,2,rate,0,"NONE","NONE"));wav.writeframes(pcm)
    return output.getvalue()

if __name__=="__main__":
    sys.stdout.buffer.write(render(**json.load(sys.stdin)))

