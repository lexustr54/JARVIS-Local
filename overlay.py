"""Click-through, non-focusable always-on-top Windows JARVIS HUD."""
import tkinter as tk
import ctypes, math, time, threading, queue, json, sys
from ctypes import wintypes

W,H=294,256
KEY="#010204"
PALETTE={"idle":"#7bdeed","listening":"#66f0d2","recording":"#66f0d2","transcribing":"#8bb6ff","thinking":"#8baaff","speaking":"#67dbe8","approval":"#ffc38c","terminal":"#f8cf83","offline":"#8b9eb7","observing":"#78e5f3","reviewing":"#a3f0c0"}

def main():
    root=tk.Tk();root.title("JARVIS HUD")
    root.overrideredirect(True);root.configure(bg=KEY);root.wm_attributes("-transparentcolor",KEY);root.wm_attributes("-topmost",True)
    x=max(0,root.winfo_screenwidth()-W-22);y=38
    root.geometry(f"{W}x{H}+{x}+{y}")
    cv=tk.Canvas(root,width=W,height=H,bg=KEY,highlightthickness=0,bd=0);cv.pack()
    root.update_idletasks()
    user32=ctypes.windll.user32
    user32.GetParent.argtypes=[wintypes.HWND];user32.GetParent.restype=wintypes.HWND
    user32.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];user32.GetWindowLongW.restype=ctypes.c_long
    user32.SetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_long]
    user32.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint]
    hwnd=user32.GetParent(root.winfo_id()) or root.winfo_id()
    # WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
    user32.SetWindowLongW(hwnd,-20,user32.GetWindowLongW(hwnd,-20)|0x80000|0x20|0x08000000|0x80)
    user32.SetWindowPos(hwnd,-1,0,0,0,0,0x0001|0x0002|0x0010|0x0020|0x0040)
    q=queue.Queue();state={"state":"idle","text":"HAZIR","partial":""};was_click=False
    def reader():
        for line in sys.stdin:
            try:q.put(json.loads(line))
            except (ValueError,TypeError):pass
        q.put({"kind":"quit"})
    threading.Thread(target=reader,daemon=True).start()
    def tick():
        nonlocal was_click
        try:
            while True:
                ev=q.get_nowait()
                if ev.get("kind")=="quit":root.destroy();return
                state.update(ev)
        except queue.Empty:pass
        ctrl=user32.GetAsyncKeyState(0x11)&0x8000
        right=user32.GetAsyncKeyState(0x02)&0x8000
        click=bool(ctrl and right)
        if click and not was_click:root.destroy();return
        was_click=click
        t=time.monotonic();mode=state.get("state","idle");accent=PALETTE.get(mode,PALETTE["idle"]);speed=1.9 if mode not in {"idle","listening"} else .6
        cv.delete("all")
        cx,cy=W/2,97
        # Original, state-responsive holographic sphere with depth-projected points.
        cv.create_oval(cx-88,cy-88,cx+88,cy+88,outline="#142e42")
        cv.create_oval(cx-83,cy-83,cx+83,cy+83,outline="#29485d")
        cv.create_arc(cx-87,cy-87,cx+87,cy+87,start=(t*38*speed)%360,extent=72,style="arc",outline=accent,width=3)
        cv.create_arc(cx-87,cy-87,cx+87,cy+87,start=(t*38*speed+180)%360,extent=36,style="arc",outline="#63819e",width=2)
        cv.create_arc(cx-77,cy-77,cx+77,cy+77,start=(-t*29*speed)%360,extent=124,style="arc",outline="#376b91",width=2)
        for j in range(48):
            a=j*math.tau/48;r1=80;r2=84 if j%4 else 88
            cv.create_line(cx+math.cos(a)*r1,cy+math.sin(a)*r1,cx+math.cos(a)*r2,cy+math.sin(a)*r2,fill=accent if j%4==0 else "#335065")
        for r,c in [(67,"#071522"),(60,"#0b1c2c"),(51,"#11283a"),(38,"#15384b"),(23,"#174653")]:
            cv.create_oval(cx-r,cy-r,cx+r,cy+r,fill=c,outline="")
        angle=t*.5*speed;co,si=math.cos(angle),math.sin(angle)
        tilt=.38;ct,st=math.cos(tilt),math.sin(tilt)
        pulse=1+.035*math.sin(t*3*speed)
        points=[]
        for j in range(196):
            y=1-2*(j+.5)/196;rad=math.sqrt(1-y*y);a=j*2.399963229728653
            x,z=rad*math.cos(a),rad*math.sin(a)
            x,z=x*co-z*si,x*si+z*co;y,z=y*ct-z*st,y*st+z*ct
            k=66*pulse*(1+.09*z)
            points.append((z,cx+x*k,cy+y*k))
        for z,x,y in sorted(points):
            r=.65+1.05*(z+1)/2
            col=accent if z>.55 else "#4c8ca7" if z>-.05 else "#21485e"
            cv.create_oval(x-r,y-r,x+r,y+r,fill=col,outline="")
        for i in range(3):
            a=t*.75*speed+i*math.tau/3
            coords=[]
            for j in range(41):
                th=j*math.tau/40
                x=math.cos(th)*71;y=math.sin(th)*20
                coords.extend((cx+x*math.cos(a)-y*math.sin(a),cy+x*math.sin(a)+y*math.cos(a)))
            cv.create_line(*coords,fill=("#4b718d" if i else accent),width=1,smooth=True)
        cv.create_oval(cx-8,cy-8,cx+8,cy+8,fill=accent,outline="")
        cv.create_oval(cx-3,cy-3,cx+3,cy+3,fill="#f2ffff",outline="")
        if mode in {"recording","speaking","transcribing"}:
            for j in range(19):
                h=3+13*abs(math.sin(t*7+j*.53));xx=cx-54+j*6
                cv.create_line(xx,cy+75-h/2,xx,cy+75+h/2,fill=accent,width=2)
        cv.create_text(cx,200,text="J A R V I S",font=("Segoe UI",11,"bold"),fill=accent)
        txt=str(state.get("text","HAZIR")).upper()[:38]
        cv.create_rectangle(14,215,W-14,249,fill="#0a1928",outline="#315365",width=1)
        cv.create_line(15,216,15,247,fill=accent,width=2)
        partial=str(state.get("partial","")).strip()
        cv.create_text(cx,225,text=txt,font=("Segoe UI",8,"bold"),fill="#dceff6")
        cv.create_text(cx,239,text=(partial[-42:] if partial else "Ctrl + Sağ Tık  •  Gizle"),font=("Segoe UI",8),fill="#91b2c8")
        root.after(38,tick)
    root.after(0,tick);root.mainloop()

if __name__=="__main__":main()
