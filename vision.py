"""On-demand screen capture, Windows UI Automation and approved computer actions.

No recording or background screenshot collection. An observation is required for
each physical action, and foreground window identity and geometry are rechecked.
"""
from __future__ import annotations
import base64, io, os, time, re, uuid, ctypes, threading
from dataclasses import dataclass
from pathlib import Path

@dataclass
class Frame:
    id:str
    left:int
    top:int
    width:int
    height:int
    display_width:int
    display_height:int
    image:str
    hwnd:int
    title:str
    rect:tuple
    timestamp:float
    controls:list
    def point(self,x,y):
        x=int(x);y=int(y)
        if not (0<=x<=1000 and 0<=y<=1000):raise ValueError("Koordinatlar 0–1000 arasında olmalı.")
        return self.left+round(x*(self.width-1)/1000),self.top+round(y*(self.height-1)/1000)
    def normalized(self,x,y):
        return round((x-self.left)*1000/max(1,self.width-1)),round((y-self.top)*1000/max(1,self.height-1))
    def metadata(self):
        return {"frame_id":self.id,"size":[self.display_width,self.display_height],"full_size":[self.width,self.height],"title":self.title,"coordinates":"0..1000 normalized x,y; use fresh frame_id for each action","controls":self.controls}
    def preview(self):return "data:image/jpeg;base64,"+self.image

def screen_intent(text):
    t=str(text).casefold()
    return bool(re.search(r"\b(ekran\w*|masaüstü\w*|screen|görüntü\w*)\b",t) and re.search(r"\b(bak|gör|görebil|görüntüle|incele|analiz|açık|ne var|göster|oku|tıkla|kontrol|yorumla|hata|ne yaz|anlat|gözlemle)\w*",t))

def dpi_awareness():
    if os.name=="nt":
        try:ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:pass

def foreground():
    if os.name!="nt":raise RuntimeError("Computer Use Windows içindir.")
    from ctypes import wintypes
    u=ctypes.windll.user32
    u.GetForegroundWindow.restype=wintypes.HWND
    u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
    u.GetWindowTextLengthW.argtypes=[wintypes.HWND]
    u.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    hwnd=u.GetForegroundWindow()
    if not hwnd:raise RuntimeError("Aktif pencere bulunamadı.")
    r=wintypes.RECT()
    if not u.GetWindowRect(hwnd,ctypes.byref(r)):raise RuntimeError("Pencere konumu okunamadı.")
    buf=ctypes.create_unicode_buffer(min(4096,u.GetWindowTextLengthW(hwnd)+1))
    u.GetWindowTextW(hwnd,buf,len(buf))
    return int(hwnd),buf.value,(r.left,r.top,r.right,r.bottom)

def primary_bounds():
    from ctypes import wintypes
    u=ctypes.windll.user32
    return 0,0,int(u.GetSystemMetrics(0)),int(u.GetSystemMetrics(1))

def uia_controls(hwnd,bounds,limit=70):
    """Accessibility names only; skip Edit/password values. UI may not expose all controls."""
    try:
        from pywinauto import Desktop
        root=Desktop(backend="uia").window(handle=hwnd)
        items=root.descendants()
        out=[];l,t,r,b=bounds
        allowed={"Button","Hyperlink","MenuItem","TabItem","CheckBox","RadioButton","ComboBox","ListItem","TreeItem","Edit","Text","Pane","ToolBar","DataItem"}
        for item in items:
            if len(out)>=limit:break
            try:
                info=item.element_info;typ=info.control_type
                if typ not in allowed or not item.is_visible() or not item.is_enabled():continue
                rect=info.rectangle;x=(rect.left+rect.right)//2;y=(rect.top+rect.bottom)//2
                if not (l<=x<r and t<=y<b):continue
                name=str(info.name or "")[:100] if typ!="Edit" else "Metin alanı"
                if not name and typ not in {"Button","Edit","ComboBox"}:continue
                out.append({"id":str(len(out)+1),"name":name,"type":typ,"x":round((x-l)*1000/max(1,r-l-1)),"y":round((y-t)*1000/max(1,b-t-1))})
            except Exception:continue
        return out
    except Exception:return []

def capture_frame(mode="window",include_controls=True):
    """Capture only at invocation. Images stay in RAM."""
    import mss
    from PIL import Image
    hwnd,title,rect=foreground()
    if title.startswith("JARVIS •"):raise RuntimeError("JARVIS kendi penceresini görmemeli; hedef uygulamayı öne al.")
    with mss.mss() as sct:
        virtual=sct.monitors[0]
        vl,vt=virtual["left"],virtual["top"];vr=vl+virtual["width"];vb=vt+virtual["height"]
        if mode=="monitor":
            # Screen containing current window center.
            center=((rect[0]+rect[2])/2,(rect[1]+rect[3])/2)
            selected=next((m for m in sct.monitors[1:] if m["left"]<=center[0]<m["left"]+m["width"] and m["top"]<=center[1]<m["top"]+m["height"]),sct.monitors[1])
            l,t,r,b=selected["left"],selected["top"],selected["left"]+selected["width"],selected["top"]+selected["height"]
        else:
            l,t,r,b=max(vl,rect[0]),max(vt,rect[1]),min(vr,rect[2]),min(vb,rect[3])
        if r-l<50 or b-t<50:raise RuntimeError("Ekran alanı okunamadı; hedef pencereyi aç.")
        shot=sct.grab({"left":l,"top":t,"width":r-l,"height":b-t})
        image=Image.frombytes("RGB",shot.size,shot.rgb)
    original=image.size
    # Keep dense text legible without exhausting 8GB VRAM.
    image.thumbnail((1600,1100),Image.Resampling.LANCZOS)
    mem=io.BytesIO();image.save(mem,format="JPEG",quality=88,optimize=True)
    if include_controls:
        # Some UI Automation providers can hang: return a bounded best-effort snapshot.
        result=[];done=threading.Event()
        def inspect():
            try:result.extend(uia_controls(hwnd,(l,t,r,b)))
            finally:done.set()
        threading.Thread(target=inspect,daemon=True).start();done.wait(1.4)
        controls=list(result)
    else:controls=[]
    return Frame(uuid.uuid4().hex,l,t,original[0],original[1],image.width,image.height,base64.b64encode(mem.getvalue()).decode("ascii"),hwnd,title,rect,time.monotonic(),controls)

HOTKEYS={"tab","shift+tab","enter","esc","backspace","delete","up","down","left","right","pageup","pagedown","home","end","ctrl+l","ctrl+f","ctrl+a","ctrl+c","ctrl+v","ctrl+s","ctrl+z","ctrl+y","ctrl+tab","ctrl+shift+tab","f5"}
ACTIONS={"computer_click","computer_type","computer_key","computer_scroll"}
class Computer:
    def __init__(self):self.frame=None
    def clear(self):self.frame=None
    def observe(self,mode="window",include_controls=True):
        self.frame=capture_frame(mode,include_controls);return self.frame
    def validate(self,tool,args):
        if tool not in ACTIONS:raise ValueError("Bilinmeyen Computer Use işlemi.")
        frame=self.frame
        if not frame or args.get("frame_id")!=frame.id:raise ValueError("Önce observe_screen ile güncel ekranı al; geçersiz frame_id.")
        if time.monotonic()-frame.timestamp>150:raise ValueError("Ekran görüntüsü eskidi. Önce yeniden gözlemle.")
        if tool=="computer_click":
            if args.get("control_id"):
                if not any(c["id"]==args["control_id"] for c in frame.controls):raise ValueError("Kontrol kimliği geçersiz.")
            else:frame.point(args.get("x","-1"),args.get("y","-1"))
        elif tool=="computer_type":
            text=args.get("text","")
            if not text or len(text)>3000 or "\x00" in text or any(c in text for c in "\r\n\t"):raise ValueError("Tek satır, 1–3000 karakter metin girilebilir.")
        elif tool=="computer_key" and args.get("keys","").lower() not in HOTKEYS:
            raise ValueError("Bu tuş kombinasyonu izinli değil.")
        elif tool=="computer_scroll":
            n=int(args.get("amount","0"))
            if n==0 or abs(n)>10:raise ValueError("Kaydırma miktarı -10..10, sıfır hariç.")
        return frame
    def target_point(self,tool,args,frame):
        if tool=="computer_click":
            if args.get("control_id"):
                item=next(c for c in frame.controls if c["id"]==args["control_id"])
                return frame.point(item["x"],item["y"])
            return frame.point(args["x"],args["y"])
        return None
    def _verify_click_image(self,frame,x,y):
        """Compare the visible patch at the approved point with the original observation."""
        import mss
        from PIL import Image,ImageChops,ImageStat
        # Compare in displayed-image coordinates; avoid dynamic content elsewhere.
        fx=(x-frame.left)*frame.display_width/frame.width
        fy=(y-frame.top)*frame.display_height/frame.height
        px,py=round(fx),round(fy)
        box=(max(0,px-20),max(0,py-13),min(frame.display_width,px+21),min(frame.display_height,py+14))
        before=Image.open(io.BytesIO(base64.b64decode(frame.image))).convert("RGB").crop(box)
        with mss.mss() as sct:
            shot=sct.grab({"left":frame.left,"top":frame.top,"width":frame.width,"height":frame.height})
            after=Image.frombytes("RGB",shot.size,shot.rgb).resize((frame.display_width,frame.display_height),Image.Resampling.LANCZOS).crop(box)
        diff=ImageStat.Stat(ImageChops.difference(before,after)).mean
        if sum(diff)/3>17:raise RuntimeError("Tıklama bölgesi gözlemden sonra değişti. Yeniden gözlem gerekli.")
    def perform(self,tool,args,cancel):
        frame=self.validate(tool,args)
        if cancel.is_set():return {"cancelled":True}
        hwnd,title,rect=foreground()
        if hwnd!=frame.hwnd or tuple(rect)!=tuple(frame.rect):
            self.clear();raise RuntimeError("Hedef pencere değişti/taşındı. Güvenlik için yeniden gözlemle.")
        import pyautogui as gui
        gui.FAILSAFE=True;gui.PAUSE=.07
        if cancel.is_set():return {"cancelled":True}
        # Screen state has to be observed again after every action.
        self.clear()
        if tool=="computer_click":
            x,y=self.target_point(tool,args,frame)
            # Point must belong to the observed foreground window, not another visible monitor app.
            l,t,r,b=frame.rect
            if not(l<=x<r and t<=y<b):raise ValueError("Tıklama hedef pencerenin dışında.")
            # Check top-level window at point; never click through an unexpected pop-up.
            from ctypes import wintypes
            u=ctypes.windll.user32
            u.WindowFromPoint.argtypes=[wintypes.POINT];u.WindowFromPoint.restype=wintypes.HWND
            u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
            at=u.WindowFromPoint(wintypes.POINT(x,y));top=u.GetAncestor(at,2) if at else 0
            if int(top or at or 0)!=frame.hwnd:raise RuntimeError("Tıklama konumunda farklı pencere var; yeniden gözlemle.")
            self._verify_click_image(frame,x,y)
            if cancel.is_set():return {"cancelled":True}
            if foreground()[0]!=frame.hwnd:raise RuntimeError("Hedef pencere değişti.")
            gui.click(x,y)
        elif tool=="computer_type":
            # Win32 Unicode injection: no clipboard or disk side effects.
            from ctypes import wintypes
            ULONG_PTR=ctypes.c_size_t
            class KEYBDINPUT(ctypes.Structure):
                _fields_=[("wVk",wintypes.WORD),("wScan",wintypes.WORD),("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ULONG_PTR)]
            class MOUSEINPUT(ctypes.Structure):
                _fields_=[("dx",wintypes.LONG),("dy",wintypes.LONG),("mouseData",wintypes.DWORD),("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ULONG_PTR)]
            class HARDWAREINPUT(ctypes.Structure):
                _fields_=[("uMsg",wintypes.DWORD),("wParamL",wintypes.WORD),("wParamH",wintypes.WORD)]
            class INPUTUNION(ctypes.Union):
                _fields_=[("ki",KEYBDINPUT),("mi",MOUSEINPUT),("hi",HARDWAREINPUT)]
            class INPUT(ctypes.Structure):
                _fields_=[("type",wintypes.DWORD),("union",INPUTUNION)]
            u=ctypes.windll.user32
            u.SendInput.argtypes=[wintypes.UINT,ctypes.POINTER(INPUT),ctypes.c_int]
            u.SendInput.restype=wintypes.UINT
            encoded=args["text"].encode("utf-16-le")
            units=[int.from_bytes(encoded[i:i+2],"little") for i in range(0,len(encoded),2)]
            for start in range(0,len(units),24):
                if cancel.is_set():return {"cancelled":True,"partial":start>0}
                if foreground()[0]!=frame.hwnd:raise RuntimeError("Yazma sırasında pencere değişti; işlem kesildi.")
                batch=units[start:start+24];events=(INPUT*(len(batch)*2))()
                for i,unit in enumerate(batch):
                    events[2*i].type=1;events[2*i].union.ki=KEYBDINPUT(0,unit,0x0004,0,0)
                    events[2*i+1].type=1;events[2*i+1].union.ki=KEYBDINPUT(0,unit,0x0004|0x0002,0,0)
                if u.SendInput(len(events),events,ctypes.sizeof(INPUT))!=len(events):raise RuntimeError("Windows metin girişini kabul etmedi.")
                time.sleep(.025)
        elif tool=="computer_key":
            keys=args["keys"].lower().split("+")
            if len(keys)>1:gui.hotkey(*keys)
            else:gui.press(keys[0])
        elif tool=="computer_scroll":gui.scroll(int(args["amount"]))
        return {"performed":tool,"target":title,"need_new_observation":True}
