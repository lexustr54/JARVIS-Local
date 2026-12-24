"""User-approved Windows terminal and browser actions."""
import os, sys, subprocess, time, threading, json, random, re, webbrowser
from pathlib import Path
from urllib.parse import urlsplit, urlencode
from collections import deque

def safe_web_url(url):
    url=str(url).strip()
    if len(url)>2048 or any(c in url for c in "\r\n\x00"):raise ValueError("Geçersiz adres.")
    p=urlsplit(url)
    if p.scheme not in {"https","http"} or not p.hostname or p.username or p.password:
        raise ValueError("Yalnızca HTTP/HTTPS web adresleri kullanılabilir.")
    return url

def open_web(url):
    url=safe_web_url(url)
    if not webbrowser.open(url,new=2):raise RuntimeError("Tarayıcı açılamadı.")
    return {"opened_url":url}

def youtube_intent(text):
    """Recognize direct user commands only, never tool output or model text."""
    t=str(text).casefold()
    if not re.search(r"you\s*tube|yutub",t):return None
    # Only direct imperative, not a quoted example / question about behavior.
    if not re.search(r"\b(aç|ac|oynat|başlat|baslat)\b",t):return None
    if re.search(r"\b(örnek|örneğin|mesela|deme|demek|yapma|açma|açarsam|dediğimde)\b",t):return None
    if re.search(r"\b(rastgele|random)\b",t) and "video" in t:return "random"
    if re.fullmatch(r"\s*(youtube['’]?[ıiu]?|yutub[ıiu]?)\s+(aç|ac)[.!]?\s*",t):return "home"
    return None

def random_youtube(emit=lambda *x:None,cancel=None):
    """Look up public video IDs only. Never download media; browser handles playback."""
    topics=["doğa belgeseli","bilim ve teknoloji","ilginç bilgiler","uzay belgeseli","hayvanlar","mimari","robotik"]
    topic=random.SystemRandom().choice(topics)
    emit("YouTube: "+topic+" araması (yalnızca video bilgisi)\n")
    try:
        if cancel and cancel.is_set():return {"cancelled":True}
        flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
        proc=subprocess.Popen([sys.executable,"-m","yt_dlp","--ignore-config","--no-cache-dir","--flat-playlist","--skip-download","--dump-single-json","--no-warnings","--socket-timeout","6","--retries","0","ytsearch8:"+topic],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=flags)
        expires=time.monotonic()+16
        while True:
            if (cancel and cancel.is_set()) or time.monotonic()>expires:
                proc.kill();proc.communicate()
                if cancel and cancel.is_set():return {"cancelled":True}
                raise TimeoutError("Video araması zaman aşımına uğradı.")
            try:
                stdout,_=proc.communicate(timeout=.25);break
            except subprocess.TimeoutExpired:pass
        if proc.returncode!=0:raise RuntimeError("YouTube bilgisi alınamadı.")
        data=json.loads(stdout)
        options=[e for e in data.get("entries",[]) if e and re.fullmatch(r"[A-Za-z0-9_-]{11}",str(e.get("id","")))]
        if not options:raise RuntimeError("Video kimliği bulunamadı.")
        entry=random.SystemRandom().choice(options)
        if cancel and cancel.is_set():return {"cancelled":True}
        result=open_web("https://www.youtube.com/watch?v="+entry["id"])
        return {**result,"title":str(entry.get("title","YouTube videosu")),"exact_video":True}
    except Exception as e:
        if cancel and cancel.is_set():return {"cancelled":True}
        emit("Video bilgisi alınamadı; arama sayfası açılıyor.\n")
        return {**open_web("https://www.youtube.com/results?"+urlencode({"search_query":topic})),"exact_video":False,"topic":topic,"reason":str(e)[:250]}

class Terminal:
    """One explicitly approved command at a time, as the current Windows user."""
    def __init__(self):self.lock=threading.Lock()
    @staticmethod
    def validate(command):
        command=str(command)
        if not command.strip() or len(command)>12000 or "\x00" in command:raise ValueError("Komut 1–12.000 karakter olmalı.")
        return command
    def run(self,command,emit,cancel,timeout=90,cwd=None):
        command=self.validate(command)
        if os.name!="nt":raise RuntimeError("PowerShell terminali Windows içindir.")
        with self.lock:
            if cancel.is_set():return {"cancelled":True}
            exe=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
            prefix="[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new(); $OutputEncoding = [Console]::OutputEncoding; "
            proc=subprocess.Popen([str(exe),"-NoLogo","-NoProfile","-NonInteractive","-Command",prefix+command],cwd=str(cwd or Path.home()),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),text=True,encoding="utf-8",errors="replace")
            tail=deque(maxlen=128);done=threading.Event();limit=160_000;total=0
            def read():
                nonlocal total
                try:
                    while True:
                        chunk=proc.stdout.readline(512)
                        if not chunk:break
                        tail.append(chunk);previous=total;total+=len(chunk)
                        if previous<limit:emit(chunk[:limit-previous])
                        elif previous==limit:emit("\n[Çıktı görüntüleme sınırına ulaşıldı.]\n")
                finally:done.set()
            thread=threading.Thread(target=read,daemon=True);thread.start()
            started=time.monotonic();reason=""
            while proc.poll() is None:
                if cancel.is_set() or time.monotonic()-started>timeout:
                    reason="iptal" if cancel.is_set() else "zaman aşımı"
                    # Best-effort process tree stop. Completed side effects cannot be undone.
                    try:subprocess.run(["taskkill","/PID",str(proc.pid),"/T","/F"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                    except (OSError,subprocess.TimeoutExpired):pass
                    if proc.poll() is None:proc.kill()
                    break
                time.sleep(.07)
            try:code=proc.wait(timeout=5)
            except subprocess.TimeoutExpired:code=-1
            done.wait(1)
            if reason:emit("\n[Komut durduruldu: "+reason+"]\n")
            emit("\n[Çıkış kodu: "+str(code)+"]\n")
            return {"exit_code":code,"output":"".join(tail)[-14000:],"stopped":reason or None,"output_truncated":total>14000}

class Overlay:
    """Native topmost HUD subprocess; state travels only over a local pipe."""
    def __init__(self,base,on_closed):self.base=Path(base);self.on_closed=on_closed;self.process=None;self.lock=threading.RLock()
    def active(self):
        with self.lock:return self.process is not None and self.process.poll() is None
    def start(self):
        if os.name!="nt":return False
        with self.lock:
            if self.active():return True
            self.process=subprocess.Popen([sys.executable,"-u",str(self.base/"overlay.py")],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True,encoding="utf-8",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            p=self.process
        def monitor():
            p.wait()
            with self.lock:
                if self.process is p:self.process=None;notify=True
                else:notify=False
            if notify:self.on_closed()
        threading.Thread(target=monitor,daemon=True).start()
        return True
    def update(self,**data):
        with self.lock:
            if not self.active():return
            try:self.process.stdin.write(json.dumps(data,ensure_ascii=False)+"\n");self.process.stdin.flush()
            except (OSError,ValueError):pass
    def stop(self):
        with self.lock:
            if not self.active():return
            self.update(kind="quit")
