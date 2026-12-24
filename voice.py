"""Offline microphone VAD, rolling Whisper captions and speed-adjustable Piper."""
from pathlib import Path
from collections import deque
import threading, queue, time, math, tempfile, wave, os

BASE=Path(__file__).resolve().parent
WHISPER=BASE/"models"/"whisper-small"
PIPER=BASE/"models"/"piper"/"tr_TR-dfki-medium.onnx"
RATE=16000
FRAME=480

class Segmenter:
    """30ms frame VAD; returns onset, partial, final events without audio I/O."""
    def __init__(self,silence=.85,threshold=.014,partial=1.05):
        self.silence=max(10,round(silence*RATE/FRAME))
        self.threshold=threshold
        self.partial=max(15,round(partial*RATE/FRAME))
        self.max_frames=round(24*RATE/FRAME)
        self.reset()
    def reset(self):
        self.pre=deque(maxlen=10); self.frames=[]; self.active=False
        self.voiced=0; self.trailing=0; self.last_partial=0; self.noise=.003
    def push(self,frame,level):
        out=[]
        loud=level>max(self.threshold,min(.055,self.noise*3.3))
        if not self.active:
            self.pre.append(frame)
            if loud: self.voiced+=1
            else:
                self.voiced=0; self.noise=.97*self.noise+.03*min(level,.025)
            if self.voiced>=3:
                self.active=True; self.frames=list(self.pre); self.trailing=0
                out.append(("onset",None))
            return out
        self.frames.append(frame)
        self.trailing=0 if loud else self.trailing+1
        if loud: self.voiced+=1
        elapsed=len(self.frames)
        if self.trailing>=self.silence or elapsed>=self.max_frames:
            frames=self.frames[:-max(0,self.trailing-5)] if self.trailing>5 else self.frames[:]
            if self.voiced>=7: out.append(("final",frames))
            else: out.append(("discard",None))
            self.reset()
        elif elapsed-self.last_partial>=self.partial and self.trailing<self.silence//2:
            self.last_partial=elapsed; out.append(("partial",self.frames[:]))
        return out

class Voice:
    def __init__(self):
        self.lock=threading.RLock(); self.decode_lock=threading.Lock()
        self.speech_lock=threading.Lock(); self.speech_stop=threading.Event()
        self.stream=None; self.session=None; self.whisper=None; self.piper=None
    def status(self):
        return {"whisper":(WHISPER/"model.bin").exists(),"piper":PIPER.exists() and Path(str(PIPER)+".json").exists()}
    def running(self):
        with self.lock: return self.session is not None and not self.session["stop"].is_set()
    def _decode(self,frames,lang,final):
        import numpy as np
        data=np.concatenate(frames,axis=0).flatten()
        if len(data)<3200 or float(np.max(np.abs(data)))<.006:return ""
        with self.decode_lock:
            self._load_whisper()
            segments,_=self.whisper.transcribe(data,language=None if lang=="auto" else lang,beam_size=1,best_of=1,temperature=0.0,vad_filter=final,condition_on_previous_text=False,without_timestamps=True)
            text=" ".join(s.text.strip() for s in segments if getattr(s,"no_speech_prob",0)<.75).strip()
            return text
    def _load_whisper(self):
        if self.whisper is None:
            from faster_whisper import WhisperModel
            self.whisper=WhisperModel(str(WHISPER),device="cpu",compute_type="int8",local_files_only=True,cpu_threads=5)
    def listen(self, paused, on_event, *, lang="tr", silence=.85, sensitivity=.014):
        """Invoke callbacks on worker threads; partials are provisional, only final submits."""
        import sounddevice as sd
        if not self.status()["whisper"]:raise RuntimeError("Whisper small kurulu değil. KURULUM.bat çalıştır.")
        self.stop_listening()
        s={"stop":threading.Event(),"audio":queue.Queue(maxsize=120),"job":None,
           "cv":threading.Condition(),"waiting":threading.Event(),"utterance":0,"final_id":0}
        import numpy as np
        def callback(indata,frames,t,status):
            if s["stop"].is_set() or paused() or s["waiting"].is_set():return
            try:
                data=indata.copy()
                if frames!=FRAME:
                    data=np.interp(np.linspace(0,max(0,frames-1),FRAME),np.arange(frames),data[:,0]).astype(np.float32).reshape(-1,1)
                s["audio"].put_nowait(data)
            except queue.Full:pass
        stream=None
        try:
            stream=sd.InputStream(samplerate=RATE,channels=1,dtype="float32",callback=callback,blocksize=FRAME)
            stream.start()
        except Exception:
            if stream is not None:stream.close()
            actual=int(sd.query_devices(kind="input")["default_samplerate"])
            stream=sd.InputStream(samplerate=actual,channels=1,dtype="float32",callback=callback,blocksize=round(actual*.03))
            try:stream.start()
            except Exception:stream.close();raise
        with self.lock:self.session=s;self.stream=stream
        segment=Segmenter(silence,sensitivity)
        def submit(kind,frames):
            with s["cv"]:
                if kind=="final":
                    s["waiting"].set();s["final_id"]=s["utterance"]
                if s["job"] and s["job"][0]=="final":return
                s["job"]=(kind,frames,s["utterance"]);s["cv"].notify()
        def capture():
            import numpy as np
            was_paused=False
            while not s["stop"].is_set():
                if paused() or s["waiting"].is_set():
                    if not was_paused:
                        segment.reset()
                        while True:
                            try:s["audio"].get_nowait()
                            except queue.Empty:break
                    was_paused=True;time.sleep(.035);continue
                was_paused=False
                try:frame=s["audio"].get(timeout=.15)
                except queue.Empty:continue
                if paused() or s["waiting"].is_set():continue
                level=float(np.sqrt(np.mean(frame*frame)))
                for kind,frames in segment.push(frame,level):
                    if kind=="onset":
                        s["utterance"]+=1;on_event("onset","")
                    elif kind=="discard":
                        s["utterance"]+=1;on_event("discard","")
                    else:submit(kind,frames)
        def decode():
            while not s["stop"].is_set():
                with s["cv"]:
                    s["cv"].wait_for(lambda:s["job"] is not None or s["stop"].is_set())
                    if s["stop"].is_set():break
                    kind,frames,uid=s["job"];s["job"]=None
                try:
                    if s["stop"].is_set():break
                    if kind=="final":on_event("transcribing","")
                    text=self._decode(frames,lang,kind=="final")
                    if s["stop"].is_set():break
                    if kind=="final":
                        if not paused():on_event("final",text)
                    elif uid==s["utterance"] and s["final_id"]!=uid and not paused():on_event("partial",text)
                except Exception as e:
                    if not s["stop"].is_set():on_event("error",str(e))
                    self.stop_listening();break
                finally:
                    if kind=="final":s["waiting"].clear()
        def warmup():
            try:
                with self.decode_lock:self._load_whisper()
            except Exception:pass  # decode worker reports an actionable error
        threading.Thread(target=warmup,daemon=True,name="jarvis-whisper-warmup").start()
        threading.Thread(target=capture,daemon=True,name="jarvis-vad").start()
        threading.Thread(target=decode,daemon=True,name="jarvis-whisper").start()
    def stop_listening(self):
        with self.lock:
            s=self.session;stream=self.stream;self.session=None;self.stream=None
            if s:
                s["stop"].set()
                with s["cv"]:s["cv"].notify_all()
            if stream:
                try:stream.abort()
                finally:stream.close()
    def speak(self,text,speed=1.25):
        if not self.status()["piper"]:raise RuntimeError("Piper ses modeli kurulu değil.")
        text=str(text).strip()[:3500]
        if not text:return
        with self.speech_lock:
            from piper import PiperVoice, SynthesisConfig
            import sounddevice as sd
            if self.piper is None:self.piper=PiperVoice.load(str(PIPER))
            self.speech_stop.clear()
            # Chunked synthesis starts playback without waiting for a whole long reply.
            import re
            chunks=[x.strip() for x in re.split(r"(?<=[.!?…])\s+|\n+",text) if x.strip()]
            config=SynthesisConfig(length_scale=1/max(.7,min(1.8,float(speed))),sentence_silence=.09)
            for chunk in chunks:
                if self.speech_stop.is_set():break
                fd,name=tempfile.mkstemp(suffix=".wav");os.close(fd)
                try:
                    with wave.open(name,"wb") as f:self.piper.synthesize_wav(chunk,f,syn_config=config)
                    if self.speech_stop.is_set():break
                    with wave.open(name,"rb") as f:
                        with sd.RawOutputStream(samplerate=f.getframerate(),channels=f.getnchannels(),dtype="int16") as out:
                            while not self.speech_stop.is_set():
                                data=f.readframes(1200)
                                if not data:break
                                out.write(data)
                            if self.speech_stop.is_set():out.abort()
                finally:Path(name).unlink(missing_ok=True)
    def stop_speaking(self):self.speech_stop.set()
    def cancel_record(self):self.stop_listening()
