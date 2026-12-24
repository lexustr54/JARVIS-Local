"""Three approval profiles; external transfers and hazardous operations remain explicit."""
import re
from urllib.parse import urlsplit

READ_ONLY={"list_files","search_files","read_file","search_documents","system_info","observe_screen"}
ALWAYS={"powershell","trash_file","rename_file","mcp_call","share_screen","share_result","external_request"}
NAV_KEYS={"tab","shift+tab","esc","up","down","left","right","pageup","pagedown","home","end","ctrl+f","ctrl+tab","ctrl+shift+tab"}
DANGEROUS=re.compile(r"\b(delete|remove|trash|pay|purchase|buy|send|submit|publish|share|install|uninstall|format|password|login|sign in|transfer|confirm|reset|sil|kaldır|öde|satın|gönder|yayınla|paylaş|yükle|kur|şifre|parola|giriş|onayla|sıfırla)\w*",re.I)
SAFE_LABEL=re.compile(r"^(?:home|back|next|previous|search|find|settings|view|open|menu|library|files|downloads|documents|history|new tab|tab|workspace|anasayfa|ana sayfa|geri|ileri|ara|arama|bul|ayarlar|görünüm|menü|kütüphane|dosyalar|indirilenler|belgeler|geçmiş|yeni sekme|sekme)(?:\b|$)",re.I)

def requires_approval(mode,tool,args,*,toolbox=None,computer=None,user_text="",direct=False):
    if mode=="always":return True
    if tool in ALWAYS:return True
    if tool in READ_ONLY:return False
    if tool=="open_app":return False  # built-in harmless allowlisted applications only
    if tool=="youtube_random":return not direct
    if tool=="open_url":
        return not direct
    if tool=="computer_scroll":return False
    if tool=="computer_key":
        return str(args.get("keys","")).lower() not in NAV_KEYS
    if tool=="computer_click":
        f=getattr(computer,"frame",None)
        if not f:return True
        # Blind coordinates are inherently unknown. Only known safe UIA labels eligible.
        item=next((x for x in f.controls if x.get("id")==args.get("control_id")),None)
        if not item:return True
        name=item.get("name","").strip()
        if not name or DANGEROUS.search(name):return True
        if item.get("type")=="TabItem":return False
        return not (mode=="relaxed" and SAFE_LABEL.search(name))
    if tool=="computer_type":
        # Only directly requested text typed into a local editor is eligible for no routine prompts.
        f=getattr(computer,"frame",None);title=str(getattr(f,"title","")).casefold();text=str(args.get("text",""))
        return not (mode=="relaxed" and text and text in user_text and ("notepad" in title or "not defteri" in title) and not DANGEROUS.search(text))
    if tool=="create_folder":
        return mode!="relaxed"
    if tool=="write_file":
        if mode!="relaxed" or toolbox is None:return True
        try:return toolbox.path(args.get("path",""),file=True).exists()
        except Exception:return True
    # Unknown, destructive or externally meaningful actions stay gated.
    return True
