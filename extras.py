"""Local retrieval, hardware telemetry, wake word and reminders."""
import re, time, json, os, sqlite3, uuid, subprocess, threading
from datetime import datetime,timedelta
from pathlib import Path
from contextlib import contextmanager

TEXT_TYPES={".txt",".md",".csv",".json",".log",".py",".js",".ts",".html",".css",".xml",".yaml",".yml",".ini",".pdf"}
def search_documents(root,query):
    """Bounded lexical RAG: matching excerpts, with actual relative file paths."""
    root=Path(root).resolve();words=list(dict.fromkeys(re.findall(r"[\wçğıöşü]{3,}",str(query).casefold())))[:12]
    if not words:raise ValueError("Belge araması için en az bir anlamlı sözcük gir.")
    hits=[];scanned=0
    for base,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=[d for d in dirs if not d.startswith(".") and d not in {"node_modules","__pycache__"} and (Path(base)/d).resolve().is_relative_to(root) and not (Path(base)/d).is_symlink() and not getattr(Path(base)/d,"is_junction",lambda:False)()]
        for name in files:
            if scanned>=180:break
            p=Path(base)/name
            if name.startswith(".") or p.suffix.lower() not in TEXT_TYPES or not p.resolve().is_relative_to(root):continue
            scanned+=1
            try:
                if p.stat().st_size>4_000_000:continue
                if p.suffix.lower()==".pdf":
                    from pypdf import PdfReader
                    reader=PdfReader(p);text="\n".join((page.extract_text() or "") for page in reader.pages[:12])[:150000]
                else:text=p.read_bytes()[:400000].decode("utf-8",errors="replace")
                lower=text.casefold()
                score=sum(min(lower.count(word),20) for word in words)
                if not score:continue
                positions=[lower.find(w) for w in words if w in lower]
                at=min(positions);excerpt=text[max(0,at-250):at+750]
                hits.append({"path":str(p.relative_to(root)).replace("\\","/"),"excerpt":excerpt,"score":score})
            except (OSError,ValueError,RuntimeError):continue
            except Exception:continue
        if scanned>=180:break
    hits.sort(key=lambda h:h["score"],reverse=True)
    return {"matches":hits[:6],"scanned":scanned,"limited":scanned>=180}

def telemetry():
    import psutil
    vm=psutil.virtual_memory()
    x={"cpu":round(psutil.cpu_percent(interval=.08)),"ram":round(vm.percent),"ram_gb":round(vm.used/2**30,1),"ram_total":round(vm.total/2**30,1),"gpu":None}
    if os.name=="nt":
        try:
            r=subprocess.run(["nvidia-smi","--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=2,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            values=[a.strip() for a in r.stdout.splitlines()[0].split(",")]
            x["gpu"]={"name":values[0],"usage":int(values[1]),"temp":int(values[2]),"vram":int(values[3]),"vram_total":int(values[4])}
        except (OSError,ValueError,IndexError,subprocess.TimeoutExpired):pass
    return x

def wake_text(text,enabled,armed_until,now=None):
    now=time.monotonic() if now is None else now
    text=str(text).strip()
    if not enabled:return text,0
    m=re.search(r"\b(?:hey\s+)?(?:jarvis|carvis|carvıs|jarvıs)\b",text,re.IGNORECASE)
    if m:return (text[m.end():].lstrip(" ,.!?:;-"),now+12)
    if now<armed_until:return text,0
    return "",armed_until

class Reminders:
    def __init__(self,db):
        self.db=Path(db)
        with self._conn() as c:c.execute("CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY,text TEXT,due REAL,repeat TEXT,enabled INTEGER)")
    @contextmanager
    def _conn(self):
        """Commit or roll back and close even when a reminder operation raises."""
        c=sqlite3.connect(self.db,timeout=10)
        try:
            c.row_factory=sqlite3.Row
            with c:
                yield c
        finally:
            c.close()
    def list(self):
        with self._conn() as c:return [dict(r) for r in c.execute("SELECT * FROM reminders ORDER BY due")]
    def add(self,text,when,repeat="once"):
        text=str(text).strip()
        if not text or len(text)>400:raise ValueError("Hatırlatma 1–400 karakter olmalı.")
        dt=datetime.fromisoformat(str(when))
        if dt.timestamp()<time.time()-30:raise ValueError("Gelecekte bir saat seç.")
        if repeat not in {"once","daily"}:raise ValueError("Tek sefer veya günlük seç.")
        with self._conn() as c:c.execute("INSERT INTO reminders VALUES(?,?,?,?,1)",(uuid.uuid4().hex,text,dt.timestamp(),repeat))
        return self.list()
    def delete(self,i):
        with self._conn() as c:c.execute("DELETE FROM reminders WHERE id=?",(str(i),))
        return self.list()
    def due(self):
        now=time.time();done=[]
        with self._conn() as c:
            for r in c.execute("SELECT * FROM reminders WHERE enabled=1 AND due<=?",(now,)).fetchall():
                done.append(dict(r))
                if r["repeat"]=="daily":
                    dt=datetime.fromtimestamp(r["due"])+timedelta(days=1)
                    while dt.timestamp()<=now:dt+=timedelta(days=1)
                    c.execute("UPDATE reminders SET due=? WHERE id=?",(dt.timestamp(),r["id"]))
                else:c.execute("UPDATE reminders SET enabled=0 WHERE id=?",(r["id"],))
        return done
