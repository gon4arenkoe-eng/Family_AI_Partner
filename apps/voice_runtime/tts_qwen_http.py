from threading import Event
import httpx,numpy as np,sounddevice as sd
class QwenHttpTTS:
    def __init__(self,base_url,voice="Ryan",sample_rate=24000): self.base_url=base_url.rstrip('/'); self.voice=voice; self.sample_rate=sample_rate
    def speak(self,text,stop_event:Event):
        payload={"model":"tts-1","input":text,"voice":self.voice,"response_format":"pcm","stream":True,"language":"Russian"}
        out=sd.OutputStream(samplerate=self.sample_rate,channels=1,dtype="float32"); out.start(); carry=b""
        try:
            with httpx.stream("POST",f"{self.base_url}/v1/audio/speech",json=payload,timeout=None) as r:
                r.raise_for_status()
                for chunk in r.iter_bytes():
                    if stop_event.is_set(): break
                    blob=carry+chunk; n=len(blob)-(len(blob)%4); carry=blob[n:]
                    if n: out.write(np.frombuffer(blob[:n],dtype=np.float32).reshape(-1,1))
        finally: out.stop(); out.close()
    def stop(self): sd.stop()
