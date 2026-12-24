"""Gemini AI Studio transport and deterministic, privacy-aware model selection."""
from __future__ import annotations
import re,json
from urllib.parse import quote

GEMINI_ENDPOINT="https://generativelanguage.googleapis.com/v1beta"
GEMINI_MODELS={"gemini-4-hydrogen":"Gemini Hydrogen","gemini-helium":"Gemini Helium"}

def model_id(value):
    value=str(value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}",value):
        raise ValueError("Gemini model kimliği harf, rakam, nokta, alt çizgi veya tire içermeli.")
    return value

def choose_route(settings,text,screen=False,gemini_ready=False,force_local=False):
    """Resolve route; the caller enforces one-time or remembered text consent."""
    s=dict(settings)
    provider=s.get("provider","ollama");reason="Seçilen model"
    if force_local:
        provider="ollama";reason="Yerel çalışma seçildi"
    elif provider=="auto":
        # Explicit local language outranks all complexity indicators.
        t=str(text).casefold()
        private=bool(re.search(r"\b(yerel|offline|internetsiz|çevrimdışı|gizli|özel bilgiler)\b",t))
        complex_task=len(t)>280 or bool(re.search(r"\b(analiz|araştır|karşılaştır|planla|kodla|programla|karmaşık|detaylı|incele|tasarla|mimari)\w*",t))
        if gemini_ready and complex_task and not private and not screen:
            provider="gemini";reason="Karmaşık görev için Gemini önerildi"
        else:
            provider="ollama";reason="Yerel Qwen; ekran ve özel veriler yerelde kalır" if screen or private else "Yerel Qwen; Gemini gerekmedi"
    s["provider"]=provider
    model=s["model"] if provider=="ollama" else s.get("gemini_model","gemini-helium") if provider=="gemini" else s.get("api_model","")
    return s,{"provider":provider,"model":model,"remote":provider!="ollama","reason":reason,"screen":bool(screen)}

def remote_scope(settings):
    """Consent is specific to the actual remote provider, endpoint and model."""
    if settings["provider"]=="gemini":
        target=["gemini",GEMINI_ENDPOINT,model_id(settings.get("gemini_model","gemini-helium"))]
    elif settings["provider"]=="api":
        from core import api_base
        target=["api",api_base(settings["api_base"]),str(settings["api_model"]).strip()]
    else:return ""
    return json.dumps(target,separators=(",",":"),ensure_ascii=False)

def remote_chat_allowed(settings):
    scope=remote_scope(settings)
    return bool(scope and scope in settings.get("remote_chat_grants",[]))

def gemini_payload(messages,agent=False,thinking="LOW"):
    contents=[];system=[]
    for msg in messages:
        role=msg.get("role")
        if role=="system":system.append(str(msg.get("content","")));continue
        parts=[]
        if msg.get("content"):parts.append({"text":str(msg["content"])})
        for pic in msg.get("images",[]):
            if isinstance(pic,str):parts.append({"inlineData":{"mimeType":"image/jpeg","data":pic}})
        if parts:contents.append({"role":"model" if role=="assistant" else "user","parts":parts})
    config={"temperature":0.2 if agent else 0.5,"maxOutputTokens":4096}
    if agent:config["responseMimeType"]="application/json"
    if thinking in {"LOW","MEDIUM","HIGH","MINIMAL"}:config["thinkingConfig"]={"thinkingLevel":thinking}
    payload={"contents":contents,"generationConfig":config}
    if system:payload["systemInstruction"]={"parts":[{"text":"\n".join(system)}]}
    return payload

def gemini_chat(settings,messages,key,agent,request):
    if not key:raise ValueError("Gemini API anahtarını Ayarlar bölümüne gir.")
    name=model_id(settings.get("gemini_model","gemini-helium"))
    payload=gemini_payload(messages,agent,settings.get("gemini_thinking","LOW") if name in GEMINI_MODELS else "")
    r=request(GEMINI_ENDPOINT+"/models/"+quote(name,safe="")+":generateContent",payload,timeout=180,extra_headers={"x-goog-api-key":key})
    candidates=r.get("candidates",[])
    if not candidates:
        reason=r.get("promptFeedback",{}).get("blockReason","boş yanıt")
        raise RuntimeError("Gemini yanıt veremedi: "+str(reason))
    p=candidates[0].get("content",{}).get("parts",[])
    text="\n".join(str(x["text"]) for x in p if x.get("text") and not x.get("thought")).strip()
    if not text:raise RuntimeError("Gemini görünür yanıt üretemedi: "+str(candidates[0].get("finishReason","bilinmiyor")))
    return text

def gemini_models(key,request):
    if not key:raise ValueError("Gemini API anahtarı gerekli.")
    result=[];token=""
    for _ in range(5):
        url=GEMINI_ENDPOINT+"/models?pageSize=100"+("&pageToken="+quote(token,safe="") if token else "")
        r=request(url,timeout=15,extra_headers={"x-goog-api-key":key})
        for m in r.get("models",[]):
            if "generateContent" in m.get("supportedGenerationMethods",[]):
                n=str(m.get("name","")).removeprefix("models/")
                if n:result.append(n)
        token=str(r.get("nextPageToken",""))
        if not token:break
    return list(dict.fromkeys(result))

def openai_payload(settings,messages,agent=False):
    # Generic API supports OpenAI vision message shape; compatibility depends on selected model.
    converted=[]
    for m in messages:
        if m.get("images"):
            content=[{"type":"text","text":str(m.get("content",""))}]
            content.extend({"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+x}} for x in m["images"])
            converted.append({"role":m["role"],"content":content})
        else:converted.append({"role":m["role"],"content":str(m.get("content",""))})
    return {"model":settings["api_model"].strip(),"messages":converted,"stream":False}
