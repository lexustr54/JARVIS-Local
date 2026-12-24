'use strict';
const $=id=>document.getElementById(id);
const state={settings:null,chats:[],chat:null,memory:[],busy:false,recording:false,micActive:false,overlayActive:false,page:"chat",remoteText:null,remoteScreen:false,remoteRoute:null,screenNext:false,reminders:[],catalog:{},geminiKeySet:false,status:"idle",hardwareBusy:false,approval:null,polling:false,ready:false};
const toolLabels={list_files:"Dosyaları listele",search_files:"Dosya ara",read_file:"Dosya oku",create_folder:"Klasör oluştur",write_file:"Dosya yaz / değiştir",rename_file:"Dosyayı taşı / yeniden adlandır",trash_file:"Geri dönüşüm kutusuna taşı",open_file:"Dosyayı aç",open_app:"Uygulama aç",system_info:"Sistem durumunu ölç",powershell:"PowerShell komutu",open_url:"Web sitesini aç",youtube_random:"Rastgele YouTube videosu",observe_screen:"Ekranı gözlemle",computer_click:"Fare tıklaması",computer_type:"Klavye ile yaz",computer_key:"Tuş kombinasyonu",computer_scroll:"Ekranı kaydır",share_screen:"Ekranı harici modele gönder",share_result:"Yerel sonucu harici modele gönder",search_documents:"Belgelerde ara",mcp_call:"MCP aracı"};
const phaseLabels={running:"Başlatıldı",done:"Tamamlandı",error:"Hata",denied:"Reddedildi"};
function bridge(){return window.pywebview?.api}
async function call(method,...args){if(!bridge())throw Error("Masaüstü köprüsü hazır değil.");return await bridge()[method](...args)}
let toastTimer;
function toast(text,error=false){const t=$("toast");t.textContent=String(text);t.classList.toggle("error",error);t.classList.remove("hidden");clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.add("hidden"),5200)}
function el(tag,cls,text){const node=document.createElement(tag);if(cls)node.className=cls;if(text!=null)node.textContent=String(text);return node}
function showPage(page){
  state.page=page;for(const p of ["chat","vision","terminal","memory","tasks","plugins","settings"]){$(p+"Page").classList.toggle("hidden",p!==page)}
  document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.page===page));
  $("pageTitle").textContent={chat:"Sohbet",vision:"Vizyon",terminal:"Terminal",memory:"Hafıza",tasks:"Hatırlatmalar",plugins:"MCP araçları",settings:"Ayarlar"}[page];
  $("pageSubtitle").textContent={chat:"Kişisel görev merkezi",vision:"Ekran algılama ve bilgisayar kontrolü",terminal:"Windows komut merkezi",memory:"Bilgilerin yalnızca bilgisayarında",tasks:"Planlanmış yerel bildirimler",plugins:"Yerel bağlantılar ve araçlar",settings:"Model, erişim ve ses yapılandırması"}[page];
  if(page==="settings")fillSettings();if(page==="memory")drawMemory();if(page==="tasks")drawReminders();if(page==="plugins")drawMcp()
}
function setStatus(status,text){
  state.status=status;state.busy=["thinking","approval","speaking","terminal","observing","reviewing"].includes(status);
  state.recording=status==="recording"||status==="transcribing";
  $("statusText").textContent=text;
  $("activityState").textContent={idle:"Hazır",listening:"Dinliyor",thinking:"İşleniyor",approval:"Onay gerekli",speaking:"Konuşuyor",transcribing:"Yazıya çevriliyor",recording:"Seni dinliyor",terminal:"PowerShell",observing:"Ekranı görüyor",reviewing:"Doğruluyor"}[status]||text;
  $("activityDescription").textContent=text;
  $("statusIcon").textContent={idle:"◈",listening:"◉",thinking:"↻",approval:"!",speaking:"◉",transcribing:"∿",recording:"●",terminal:"›_",observing:"⌖",reviewing:"✓"}[status]||"◈";
  $("welcomeState").textContent=text.toUpperCase();
  $("orb").classList.toggle("animated",state.busy||state.recording);
  $("coreOrb").classList.toggle("active",state.busy||state.recording);
  $("coreOrb").classList.toggle("speaking",status==="speaking");
  $("coreWave").classList.toggle("active",state.recording||status==="speaking");
  $("stop").classList.toggle("hidden",!state.busy);
  $("send").disabled=state.busy;$("terminalRun").disabled=state.busy;$("captureNow").disabled=state.busy;$("quickModel").disabled=state.busy;$("quickProfile").disabled=state.busy;
  $("newChat").disabled=state.busy;
  $("agentToggle").disabled=state.busy||state.settings?.provider==="api";
  $("voiceToggle").disabled=state.busy;
  if(status==="recording"){
    $("liveTranscript").classList.remove("hidden");$("partialText").textContent="Konuşmanı algılıyorum…";
  }else if(status==="transcribing"){
    $("liveTranscript").classList.remove("hidden");
  }else if(status!=="recording")$("liveTranscript").classList.add("hidden");
  drawMic(status);
}
function drawMic(status){
  $("mic").classList.toggle("recording",state.micActive);
  $("mic").title=state.micActive?"Sürekli dinlemeyi kapat":"Sürekli dinlemeyi aç";
  $("micBadge").classList.toggle("on",state.micActive);
  $("micBadge").textContent=state.micActive?(state.busy?"MİK. BEKLEMEDE":"MİK. AÇIK"):"MİK. KAPALI";
}
function drawOverlay(active){
  state.overlayActive=active;$("overlayToggle").classList.toggle("active",active);
  $("overlayToggle").title=active?"HUD'ı gizle • Ctrl + sağ tık":"HUD'ı göster";
}
function appendTerminal(value){
  const t=$("terminalOutput");t.textContent=(t.textContent+String(value)).slice(-160000);t.scrollTop=t.scrollHeight
}
function syncToggles(){
  const s=state.settings;if(!s)return;
  const local=s.provider==="ollama",auto=s.provider==="auto",gemini=s.provider==="gemini";
  const agentAllowed=local||auto||gemini&&s.remote_agent;
  $("agentToggle").classList.toggle("active",agentAllowed&&s.agent);$("agentToggle").disabled=!agentAllowed||state.busy;
  $("voiceToggle").classList.toggle("active",s.voice);
  $("screenToggle").classList.toggle("active",state.screenNext);$("screenToggle").disabled=!s.vision_enabled||state.busy;
  $("quickProfile").value=s.profile;
  $("quickModel").value=local?"ollama":auto?"auto":s.provider==="api"?"api":s.gemini_model==="gemini-4-hydrogen"?"hydrogen":s.gemini_model==="gemini-helium"?"helium":"gemini";
  $("modelLabel").textContent=local?s.model:auto?"Otomatik":gemini?s.gemini_model:(s.api_model||"API");
  $("connectionModel").textContent=local||auto?s.model:$("modelLabel").textContent;
  $("providerBadge").replaceChildren(el("span","dot"),document.createTextNode(local?" Yerel":auto?" Otomatik":" API"));
  $("approvalBadge").textContent={always:"Her işlemde onay",critical:"Kritik onay",relaxed:"Otomatik rutinler"}[s.approval_mode]||"Onay";
  $("footnote").textContent=(local?"Yerel mikrofon · Konuş, durakla, otomatik gönderilsin":auto?"Otomatik model · Harici gönderimler onaylı":"API modu · Harici gönderimler onaylı")+(s.wake_enabled?" · Hey JARVIS":"");
}
async function connection(){
  const s=state.settings;if(!s)return;
  if(s.provider==="api"||s.provider==="gemini"){$("connectionText").textContent=s.provider==="gemini"?(state.geminiKeySet?"Gemini anahtarı hazır":"Gemini anahtarı gerekli"):"Harici API seçildi";$("connectionDot").className="dot "+(state.geminiKeySet?"":"muted");return}
  $("connectionText").textContent="Ollama kontrol ediliyor";
  try{const r=await call("list_models");$("modelOptions").replaceChildren(...(r.models||[]).map(m=>{const x=el("option");x.value=m;return x}));
  const good=r.ok&&r.models.includes(s.model);$("connectionDot").className="dot "+(good?"":(r.ok?"muted":"error"));$("connectionText").textContent=good?"Ollama bağlı":r.ok?"Model bulunamadı":"Ollama çevrimdışı";if(!r.ok)$("connectionText").title=r.error||"";
  }catch(e){$("connectionText").textContent="Bağlantı hatası";$("connectionDot").className="dot error"}
}
async function refreshChats(){state.chats=await call("chats");renderChats()}
function renderChats(){
  const h=$("history");h.replaceChildren();
  state.chats.forEach(c=>{const row=el("div","history-row"+(state.chat===c.id?" active":""));const b=el("button","",c.title);b.title=c.title;b.onclick=()=>{if(state.busy){toast("Görevin tamamlanmasını bekle.");return}selectChat(c.id)};const d=el("button","trash","×");d.title="Sohbeti sil";d.onclick=async()=>{if(state.busy)return;if(!confirm("Bu sohbet kalıcı olarak silinsin mi?"))return;const r=await call("delete_chat",c.id);if(!r.ok)return toast(r.error,true);await refreshChats();if(state.chat===c.id){if(!state.chats.length)await createChat();else await selectChat(state.chats[0].id)}};row.append(b,d);h.append(row)})
}
async function selectChat(id){state.chat=id;showPage("chat");await call("activate_chat",id);const messages=await call("load_chat",id);if(state.chat!==id)return;$("conversation").replaceChildren();messages.forEach(m=>addMessage(m.role,m.content,false));$("welcome").classList.toggle("hidden",messages.length>0);renderChats();scrollBottom()}
async function createChat(){if(state.busy)return;const id=await call("new_chat");await refreshChats();await selectChat(id);$("prompt").focus()}
function scrollBottom(){$("messages").scrollTop=$("messages").scrollHeight}
function addMessage(role,text,scroll=true){
  $("welcome").classList.add("hidden");
  const msg=el("article","message "+role),avatar=el("div","avatar",role==="user"?"S":"◈"),content=el("div","message-content"),sender=el("div","sender",role==="user"?"SEN":"JARVIS"),body=el("div","text",text);
  content.append(sender,body);
  if(role==="assistant"){
    const actions=el("div","msg-actions"),copy=el("button","","▤ Kopyala"),speak=el("button","","◉ Seslendir");copy.onclick=async()=>{try{if(navigator.clipboard){await navigator.clipboard.writeText(text)}else{let t=el("textarea");t.value=text;document.body.append(t);t.select();document.execCommand("copy");t.remove()}toast("Kopyalandı")}catch{toast("Kopyalama kullanılamadı.",true)}};speak.onclick=async()=>{try{const r=await call("speak",text);if(!r.ok)toast(r.error,true);else setStatus("speaking","Seslendiriliyor")}catch(e){toast(e.message,true)}};actions.append(copy,speak);content.append(actions)
  }
  msg.append(avatar,content);$("conversation").append(msg);if(scroll)scrollBottom();
}
function openRemote(text,route,screen){
  state.remoteText=text;state.remoteRoute=route;state.remoteScreen=!!screen;
  $("remoteDetails").textContent="Hedef: "+(route.provider==="gemini"?"Google Gemini":state.settings.api_base)+"\nModel: "+route.model+"\n"+(route.reason||"")+"\n\n"+text+(route.screen?"\n\nEkran görüntüsü ayrıca onayına sunulacak.":"");
  if(!$("remoteDialog").open)$("remoteDialog").showModal();
}
async function sendRequest(consent=false,forceLocal=false,override=null,screenOverride=null,rememberRemote=false){
  if(state.busy)return;
  const text=String(override??((consent||forceLocal)?state.remoteText:$("prompt").value)??"").trim();if(!text)return;
  const screen=screenOverride??((consent||forceLocal)?state.remoteScreen:state.screenNext);
  try{
    if(!consent&&!forceLocal){const route=await call("preview_route",text,screen,false);if(route.remote&&route.confirm_remote!==false){openRemote(text,route,screen);return}}
    const scope=consent&&!forceLocal?(state.remoteRoute?.remote_scope||""):"";
    const r=await call("send",state.chat,text,consent,screen,forceLocal,rememberRemote,scope);if(!r.ok)return toast(r.error,true);
    if(Array.isArray(r.remote_chat_grants))state.settings.remote_chat_grants=r.remote_chat_grants;
    if(rememberRemote)toast("Bu API modeline normal sohbet gönderimi için izin hatırlandı.");
    $("prompt").value="";state.remoteText=null;state.remoteRoute=null;state.screenNext=false;syncToggles();setStatus("thinking","JARVIS düşünüyor");await refreshChats()
  }catch(e){toast(e.message,true)}
}
function addActivity(ev){
  const f=$("activityFeed");f.querySelector(".empty-activity")?.remove();const box=el("div","activity-item "+ev.phase);box.append(el("b","",(toolLabels[ev.tool]||ev.tool)+" · "+(phaseLabels[ev.phase]||ev.phase)),el("small","",ev.detail||""));f.append(box);f.scrollTop=f.scrollHeight
}
function approveDialog(ev){
  state.approval=ev.token;const details=$("approvalDetails");details.replaceChildren();
  const share=ev.tool==="share_screen"||ev.tool==="share_result";
  $("approvalTitle").textContent=share?"Harici veri paylaşımı":"İşlem onayı";
  $("approvalSubtitle").textContent=share?"Aşağıdaki veri API sağlayıcısına gönderilecektir.":"JARVIS bu işlemi yapmak istiyor.";
  $("approve").textContent=share?"Paylaş ve devam et":"Uygula";
  const label=el("h3","",toolLabels[ev.tool]||ev.tool);label.style.marginBottom="10px";
  const info=el("div","detail-box","Hedef: "+ev.root+"\n\n"+Object.entries(ev.args).map(([k,v])=>k+": "+v).join("\n\n"));details.append(label,info);
  if(ev.preview?.image){const wrap=el("div","approval-image"),img=el("img");img.src=ev.preview.image;img.alt="Onaylanacak ekran görüntüsü";wrap.append(img);if(typeof ev.preview.x==="number"&&typeof ev.preview.y==="number"){const marker=el("i","approval-marker");marker.style.left=(ev.preview.x/10)+"%";marker.style.top=(ev.preview.y/10)+"%";wrap.append(marker)}details.append(wrap)}
  if(ev.tool==="powershell"){const p=el("p","warning","Bu PowerShell komutu mevcut kullanıcı yetkilerinle çalışır. Dosya, uygulama ve sistem değişiklikleri yapabilir. Tam komutu incele.");p.style.marginTop="10px";details.append(p)}
  if(ev.tool==="write_file"){const p=el("p","hint","Hedef dosya zaten varsa içeriği değiştirilebilir.");details.append(p)}
  if(share){const p=el("p","warning","Onayladığında bu içerik yerel bilgisayarın dışına çıkar. Gizli bilgileri kontrol et.");p.style.marginTop="8px";details.append(p)}
  if(!$("approvalDialog").open)$("approvalDialog").showModal();
}
function screenUpdate(ev){
  const m=ev.metadata||{};$("screenImage").src=ev.image;$("screenImage").classList.remove("hidden");$("screenEmpty").classList.add("hidden");
  $("screenDot").className="dot";$("screenTitle").textContent=m.title||"Ekran";$("screenSize").textContent=(m.full_size||[]).join(" × ")+" px";
  const list=$("controlsList");list.replaceChildren();const controls=m.controls||[];$("controlsCount").textContent=String(controls.length);
  for(const control of controls){const item=el("div","control-item");const right=el("div");right.append(el("strong","",control.name||control.type),el("small","",control.type+" · "+control.x+","+control.y));item.append(el("span","control-index","#"+control.id),right);list.append(item)}
  if(!controls.length)list.append(el("small","","Bu pencere erişilebilirlik kontrolü sunmadı. Görüntü analizi kullanılabilir."))
}
function screenClear(){ $("screenImage").removeAttribute("src");$("screenImage").classList.add("hidden");$("screenEmpty").classList.remove("hidden");$("screenDot").className="dot muted";$("screenTitle").textContent="Henüz gözlem yok";$("screenSize").textContent="—";$("controlsCount").textContent="0";$("controlsList").replaceChildren(el("small","","Henüz gözlem yok."))}
async function poll(){
  if(!state.ready||state.polling)return;state.polling=true;
  try{for(const ev of await call("poll")){
    switch(ev.kind){
      case "status":setStatus(ev.state,ev.text);break;
      case "user":if(state.chat===ev.chat)addMessage("user",ev.text);await refreshChats();break;
      case "answer":if(state.chat===ev.chat)addMessage("assistant",ev.text);await refreshChats();break;
      case "activity":addActivity(ev);break;
      case "approval":approveDialog(ev);break;
      case "approval_end":state.approval=null;if($("approvalDialog").open)$("approvalDialog").close();break;
      case "error":toast(ev.text,true);break;
      case "notice":toast(ev.text);break;
      case "partial":if(ev.text){$("liveTranscript").classList.remove("hidden");$("partialText").textContent=ev.text;}else $("liveTranscript").classList.add("hidden");break;
      case "remote_transcript":$("prompt").value=ev.text;showPage("chat");openRemote(ev.text,ev.route||await call("preview_route",ev.text,false,false),false);break;
      case "route":$("modelLabel").textContent=ev.model;$("providerBadge").replaceChildren(el("span","dot"),document.createTextNode(ev.remote?" "+ev.model:" Yerel Qwen"));break;
      case "screen":screenUpdate(ev);break;
      case "screen_clear":screenClear();break;
      case "reminder":toast("Hatırlatma: "+ev.text);state.reminders=await call("list_reminders");if(state.page==="tasks")drawReminders();break;
      case "mic_state":state.micActive=ev.active;drawMic();break;
      case "overlay":drawOverlay(ev.active);break;
      case "terminal_start":appendTerminal("\n━━ "+(ev.origin==="agent"?"JARVIS":"SEN")+" ━━\nPS "+ev.cwd+"> "+ev.command+"\n");$("terminalStatus").textContent="ÇALIŞIYOR";break;
      case "terminal_output":appendTerminal(ev.text);break;
      case "terminal_end":$("terminalStatus").textContent=ev.stopped?"DURDURULDU":ev.result===0?"TAMAMLANDI":"ÇIKIŞ "+ev.result;break;
    }
  }}catch(e){console.error(e)}finally{state.polling=false}
}
function fillSettings(){
  const s=state.settings;if(!s)return;
  const count=(s.remote_chat_grants||[]).length;
  $("remoteGrantStatus").textContent=count?count+" API/model için otomatik sohbet onayı kayıtlı.":"Her API sohbeti öncesinde onay isteniyor.";
  $("resetRemoteGrants").disabled=!count;for(const k of ["provider","model","context","root","language","profile"])$(k).value=s[k];
  $("apiBase").value=s.api_base;$("apiModel").value=s.api_model;$("apiKey").value="";
  $("geminiModel").value=s.gemini_model;$("geminiKey").value="";$("geminiThinking").value=s.gemini_thinking;$("geminiKeyStatus").textContent=state.geminiKeySet?"Oturum anahtarı hazır.":"Anahtar henüz girilmedi.";
  $("agent").checked=s.agent;$("voice").checked=s.voice;$("autoListen").checked=s.auto_listen;$("voiceSpeed").value=s.voice_speed;$("silenceMs").value=s.silence_ms;$("sensitivity").value=s.sensitivity;$("shellEnabled").checked=s.shell_enabled;$("overlay").checked=s.overlay;
  $("visionEnabled").checked=s.vision_enabled;$("computerEnabled").checked=s.computer_enabled;$("wakeEnabled").checked=s.wake_enabled;$("bargeEnabled").checked=s.barge_enabled;$("reviewEnabled").checked=s.review_enabled;$("remoteAgent").checked=s.remote_agent;$("captureMode").value=s.capture_mode;$("approvalMode").value=s.approval_mode;rangeLabels();providerFields()
}
function providerFields(){
  const p=$("provider").value,local=p==="ollama",auto=p==="auto",gemini=p==="gemini";
  $("ollamaFields").classList.toggle("hidden",!(local||auto));$("geminiFields").classList.toggle("hidden",!(gemini||auto));$("apiFields").classList.toggle("hidden",p!=="api");
  $("settingsMode").textContent=local?"Yerel":auto?"Otomatik":"API";$("agent").disabled=p==="api";
}
async function applySettings(changes,quiet=false){
  try{const r=await call("save_settings",changes);if(!r.ok){toast(r.error,true);return false}
    state.settings=r.settings;if(typeof r.gemini_key_set==="boolean")state.geminiKeySet=r.gemini_key_set;if(r.mcp_catalog)state.catalog=r.mcp_catalog;
    syncToggles();if(!quiet)toast("Ayarlar kaydedildi.");return true
  }catch(e){toast(e.message,true);return false}
}
async function saveSettings(extra={}){
  const changes={provider:$("provider").value,model:$("model").value,context:Number($("context").value),api_base:$("apiBase").value,api_model:$("apiModel").value,api_key:$("apiKey").value,gemini_model:$("geminiModel").value,gemini_key:$("geminiKey").value,gemini_thinking:$("geminiThinking").value,agent:$("agent").checked,voice:$("voice").checked,language:$("language").value,auto_listen:$("autoListen").checked,voice_speed:Number($("voiceSpeed").value),silence_ms:Number($("silenceMs").value),sensitivity:Number($("sensitivity").value),shell_enabled:$("shellEnabled").checked,overlay:$("overlay").checked,vision_enabled:$("visionEnabled").checked,computer_enabled:$("computerEnabled").checked,capture_mode:$("captureMode").value,profile:$("profile").value,wake_enabled:$("wakeEnabled").checked,barge_enabled:$("bargeEnabled").checked,review_enabled:$("reviewEnabled").checked,remote_agent:$("remoteAgent").checked,approval_mode:$("approvalMode").value,...extra};
  if(await applySettings(changes)){fillSettings();connection()}
}
async function toggle(key){if(state.busy)return;await applySettings({[key]:!state.settings[key]},true)}
async function quickModel(){
  const v=$("quickModel").value;
  const changes=v==="hydrogen"?{provider:"gemini",gemini_model:"gemini-4-hydrogen"}:v==="helium"?{provider:"gemini",gemini_model:"gemini-helium"}:{provider:v};
  if(await applySettings(changes,true)){connection();if(state.settings.provider==="gemini"&&!state.geminiKeySet)toast("Gemini API anahtarını ayarlardan gir.")}else syncToggles()
}
async function getGemini(){
  try{$("getGeminiModels").disabled=true;const r=await call("list_gemini",$("geminiKey").value);if(!r.ok)return toast(r.error,true);
    state.geminiKeySet=true;$("geminiKey").value="";$("geminiKeyStatus").textContent="Anahtar doğrulandı. "+r.models.length+" model bulundu.";
    const models=[...new Set(["gemini-helium","gemini-4-hydrogen",...r.models])];$("geminiOptions").replaceChildren(...models.map(m=>{const o=el("option");o.value=m;return o}));toast("Gemini modelleri getirildi.")
  }catch(e){toast(e.message,true)}finally{$("getGeminiModels").disabled=false}
}
function drawReminders(){
  const list=$("reminderList");list.replaceChildren();
  if(!state.reminders.length){list.append(el("p","hint","Henüz hatırlatma yok."));return}
  for(const r of state.reminders){const card=el("div","reminder-card"),head=el("div","reminder-head"),b=el("button","secondary","Sil");
    head.append(el("strong","",r.text),b);b.onclick=async()=>{const x=await call("delete_reminder",r.id);state.reminders=x.reminders;drawReminders()};
    card.append(head,el("small","",new Date(r.due*1000).toLocaleString("tr-TR")+" · "+(r.repeat==="daily"?"Her gün":"Tek sefer")+(r.enabled?"":" · Tamamlandı")));list.append(card)}
}
async function addReminder(){const r=await call("add_reminder",$("reminderText").value,$("reminderWhen").value,$("reminderRepeat").value);if(!r.ok)return toast(r.error,true);state.reminders=r.reminders;$("reminderText").value="";drawReminders();toast("Hatırlatma eklendi.")}
function drawMcp(){
  $("mcpConfig").value=state.settings.mcp_config||"{}";let config={};try{config=JSON.parse(state.settings.mcp_config||"{}")}catch{}
  const box=$("mcpServers");box.replaceChildren();
  if(!Object.keys(config).length){box.append(el("p","hint","Henüz MCP sunucusu eklenmedi."));return}
  for(const [name,c] of Object.entries(config)){
    const card=el("div","mcp-card"),head=el("div","mcp-head"),b=el("button","secondary","Araçları keşfet");head.append(el("strong","",name),b);card.append(head,el("div","mcp-command",c.command+" "+(c.args||[]).join(" ")));
    b.onclick=async()=>{if(!confirm("Bu yerel MCP programı başlatılsın mı?\n"+c.command+" "+(c.args||[]).join(" ")))return;b.disabled=true;try{const r=await call("mcp_discover",name,true);if(!r.ok)return toast(r.error,true);state.catalog=r.catalog;drawMcp();toast(r.tools.length+" araç bulundu.")}catch(e){toast(e.message,true)}finally{b.disabled=false}};
    for(const t of state.catalog[name]||[])card.append(el("div","mcp-tool-row",t.name+" · "+(t.description||"")));box.append(card)
  }
}
async function hardware(){
  if(state.hardwareBusy)return;state.hardwareBusy=true;
  try{const r=await call("hardware");if(!r.ok)return;
    function meter(k,value,text){$(k+"Bar").style.width=(Number.isFinite(value)?Math.max(0,Math.min(100,value)):0)+"%";$(k+"Value").textContent=text}
    meter("cpu",r.cpu,r.cpu+"%");meter("ram",r.ram,r.ram+"%");const g=r.gpu;
    if(g){meter("gpu",g.usage,g.usage+"%");const v=Math.round(g.vram*100/Math.max(1,g.vram_total));meter("vram",v,v+"%");$("gpuTemp").textContent=g.temp+"°C"}else{meter("gpu",0,"—");meter("vram",0,"—");$("gpuTemp").textContent="GPU —"}
  }catch{}finally{state.hardwareBusy=false}
}
function drawMemory(){const list=$("memoryList");list.replaceChildren();if(!state.memory.length){list.append(el("p","empty-activity","Henüz kayıtlı hafıza notu yok."));return}state.memory.forEach(m=>{const row=el("div","memory-item");row.append(el("p","",m.content));const b=el("button","","Sil");b.onclick=async()=>{const r=await call("delete_memory",m.id);state.memory=r.memory;drawMemory()};row.append(b);list.append(row)})}
function rangeLabels(){
  $("speedValue").textContent=Number($("voiceSpeed").value).toFixed(2)+"×";
  $("silenceValue").textContent=$("silenceMs").value+" ms";
  $("sensitivityValue").textContent=$("sensitivity").value;
}
async function mic(){
  $("mic").disabled=true;
  try{const r=await call("mic_set",!state.micActive);if(!r.ok){toast(r.error,true);return}state.settings=r.settings;state.micActive=r.active;drawMic();toast(r.active?"Sürekli mikrofon açıldı.":"Mikrofon kapandı.")}catch(e){toast(e.message,true)}finally{$("mic").disabled=false}
}
async function overlayToggle(){
  try{const r=await call("overlay_set",!state.overlayActive);if(!r.ok)return toast(r.error,true);state.settings.overlay=r.active;drawOverlay(r.active)}catch(e){toast(e.message,true)}
}
async function terminalRun(){
  if(state.busy)return;
  const command=$("terminalInput").value.trim();if(!command)return;
  try{const r=await call("terminal_send",command);if(!r.ok)return toast(r.error,true);$("terminalInput").value="";setStatus("terminal","PowerShell çalışıyor")}catch(e){toast(e.message,true)}
}
function wire(){
  document.querySelectorAll(".nav").forEach(b=>b.onclick=()=>showPage(b.dataset.page));
  document.querySelectorAll("[data-prompt]").forEach(b=>b.onclick=()=>{$("prompt").value=b.dataset.prompt;$("prompt").focus()});
  $("newChat").onclick=createChat;$("send").onclick=()=>sendRequest();$("prompt").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();sendRequest()}});
  $("agentToggle").onclick=()=>toggle("agent");$("voiceToggle").onclick=()=>toggle("voice");$("mic").onclick=mic;
  $("screenToggle").onclick=()=>{state.screenNext=!state.screenNext;syncToggles();toast(state.screenNext?"Sonraki mesajda ekran incelenecek.":"Ekran eki kaldırıldı.")};
  $("captureNow").onclick=()=>{if(!state.settings.vision_enabled)return toast("Ekran algılamayı ayarlardan aç.",true);showPage("chat");$("prompt").value="Ekranımı incele ve ne gördüğünü anlat.";sendRequest(false,false,null,true)};
  $("clearScreen").onclick=async()=>{await call("clear_screen");screenClear()};
  $("quickModel").onchange=quickModel;$("quickProfile").onchange=()=>applySettings({profile:$("quickProfile").value},true);
  $("addReminder").onclick=addReminder;$("saveMcp").onclick=async()=>{if(await applySettings({mcp_config:$("mcpConfig").value}))drawMcp()};
  $("getGeminiModels").onclick=getGemini;$("forgetGeminiKey").onclick=()=>saveSettings({forget_gemini_key:true,gemini_key:""});
  $("stop").onclick=async()=>{await call("stop");toast("Durdurma istendi.")};
  $("visionStop").onclick=$("stop").onclick;$("terminalStop").onclick=$("stop").onclick;$("terminalRun").onclick=terminalRun;$("terminalInput").addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();terminalRun()}});$("terminalClear").onclick=()=>{$("terminalOutput").textContent="Terminal temizlendi.\n"};
  $("terminalOpen").onclick=()=>showPage("terminal");$("overlayToggle").onclick=overlayToggle;["voiceSpeed","silenceMs","sensitivity"].forEach(id=>$(id).addEventListener("input",rangeLabels));
  $("provider").onchange=providerFields;$("saveSettings").onclick=()=>saveSettings();$("forgetKey").onclick=()=>saveSettings({forget_key:true,api_key:""});$("refreshModels").onclick=connection;
  $("chooseRoot").onclick=async()=>{const r=await call("choose_root");if(r.ok){state.settings=r.settings;$("root").value=r.settings.root;toast("Çalışma klasörü değiştirildi.")}else if(!r.cancelled)toast(r.error,true)};
  $("addMemory").onclick=async()=>{const r=await call("add_memory",$("memoryInput").value);if(!r.ok)return toast(r.error,true);state.memory=r.memory;$("memoryInput").value="";drawMemory()};
  $("clearActivity").onclick=()=>{$("activityFeed").replaceChildren(el("div","empty-activity","İşlemler burada görünecek."))};
  $("activityToggle").onclick=()=>{const shell=document.querySelector(".shell");if(window.innerWidth<=940){shell.classList.toggle("show-activity");shell.classList.remove("no-activity")}else shell.classList.toggle("no-activity")};
  $("approve").onclick=async()=>{if(state.approval)await call("approve",state.approval,true);$("approvalDialog").close()};
  $("deny").onclick=async()=>{if(state.approval)await call("approve",state.approval,false);$("approvalDialog").close()};
  $("approvalDialog").addEventListener("cancel",()=>{if(state.approval)call("approve",state.approval,false)});
  $("confirmRemote").onclick=()=>{$("remoteDialog").close();return sendRequest(true)};
  $("rememberRemote").onclick=()=>{$("remoteDialog").close();return sendRequest(true,false,null,null,true)};
  $("resetRemoteGrants").onclick=async()=>{try{const r=await call("reset_remote_chat_grants");if(!r.ok)return toast(r.error,true);state.settings=r.settings;fillSettings();toast("API sohbet onayları sıfırlandı.")}catch(e){toast(e.message,true)}};
  $("localInstead").onclick=()=>{$("remoteDialog").close();sendRequest(false,true)};
  $("cancelRemote").onclick=()=>{$("remoteDialog").close();state.remoteText=null};
  $("remoteDialog").addEventListener("cancel",()=>{state.remoteText=null});
  document.addEventListener("keydown",e=>{if(e.ctrlKey&&e.altKey&&e.key==="Escape"){e.preventDefault();call("stop");toast("Acil durdurma istendi.")}});
}
function startCoreAnimation(){
  const canvases=[$("heroCanvas"),$("coreCanvas")].filter(c=>typeof c.getContext==="function");
  if(!canvases.length||typeof window.requestAnimationFrame!=="function")return;
  const N=340, golden=Math.PI*(3-Math.sqrt(5)), points=[];
  for(let i=0;i<N;i++){const y=1-2*(i+.5)/N,r=Math.sqrt(1-y*y),a=i*golden;points.push([r*Math.cos(a),y,r*Math.sin(a)])}
  const palette={idle:[101,226,238],listening:[82,245,204],recording:[91,255,201],transcribing:[134,183,255],thinking:[150,159,255],observing:[91,216,255],approval:[255,185,108],speaking:[121,239,255],terminal:[255,208,125],reviewing:[145,220,255]};
  const reduced=window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
  let last=0;
  function render(canvas,t){
    const w=canvas.clientWidth,h=canvas.clientHeight;if(!w||!h)return;
    const dpr=Math.min(window.devicePixelRatio||1,1.8),W=Math.round(w*dpr),H=Math.round(h*dpr);
    if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H}
    const ctx=canvas.getContext("2d");if(!ctx)return;
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
    const cx=w/2,cy=h/2,S=Math.min(w,h),R=S*.28,mode=state.status||"idle",color=palette[mode]||palette.idle;
    const active=["thinking","observing","recording","speaking","terminal","reviewing"].includes(mode),speed=active?.62:.20,angle=reduced?0:t*speed;
    const pulse=mode==="speaking"?1+.047*Math.sin(t*8):1+.014*Math.sin(t*2.2);
    const rgba=(a)=>"rgba("+color.join(",")+","+a+")";
    let g=ctx.createRadialGradient(cx,cy,0,cx,cy,S*.49);g.addColorStop(0,rgba(.18));g.addColorStop(.48,rgba(.075));g.addColorStop(1,rgba(0));ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
    ctx.save();ctx.translate(cx,cy);
    // Technical rings and precise scale marks.
    for(let i=0;i<4;i++){ctx.beginPath();ctx.arc(0,0,S*(.33+i*.037),0,Math.PI*2);ctx.strokeStyle=rgba(.14-i*.022);ctx.lineWidth=1;ctx.stroke()}
    for(let i=0;i<80;i++){const a=i*Math.PI*2/80,outer=S*.45,inner=outer-(i%5===0?S*.024:S*.009);ctx.beginPath();ctx.moveTo(Math.cos(a)*inner,Math.sin(a)*inner);ctx.lineTo(Math.cos(a)*outer,Math.sin(a)*outer);ctx.strokeStyle=rgba(i%5===0?.5:.18);ctx.lineWidth=i%5===0?1.1:.6;ctx.stroke()}
    for(let j=0;j<3;j++){ctx.save();ctx.rotate(angle*(j%2?-.7:1)+j*2.1);ctx.beginPath();ctx.arc(0,0,S*(.35+j*.03),.05,1.1+j*.32);ctx.lineWidth=j===0?2:1.35;ctx.strokeStyle=rgba(.8-j*.12);ctx.shadowBlur=9;ctx.shadowColor=rgba(.6);ctx.stroke();ctx.restore()}
    // Tilted luminous orbital paths.
    for(let j=0;j<3;j++){ctx.save();ctx.rotate(j*Math.PI/3+angle*.18);ctx.beginPath();ctx.ellipse(0,0,R*1.33,R*.48,0,0,Math.PI*2);ctx.strokeStyle=rgba(.26);ctx.lineWidth=.9;ctx.stroke();const a=angle*2+j*2.2;ctx.fillStyle=rgba(.95);ctx.shadowBlur=10;ctx.shadowColor=rgba(.9);ctx.beginPath();ctx.arc(Math.cos(a)*R*1.33,Math.sin(a)*R*.48,2.5,0,Math.PI*2);ctx.fill();ctx.restore()}
    // Point-cloud sphere with perspective and depth.
    const ca=Math.cos(angle),sa=Math.sin(angle),tilt=.30+.08*Math.sin(t*.6),ct=Math.cos(tilt),st=Math.sin(tilt);
    const projected=points.map(([x,y,z],i)=>{let X=x*ca+z*sa,Z=-x*sa+z*ca,Y=y*ct-Z*st;Z=y*st+Z*ct;const p=1/(1.8-Z*.42);return [X*R*1.7*p*pulse,Y*R*1.7*p*pulse,Z,i]});projected.sort((a,b)=>a[2]-b[2]);
    for(const [x,y,z,i] of projected){const brightness=(z+1)/2,alpha=.14+brightness*.76;ctx.fillStyle=rgba(alpha);ctx.beginPath();ctx.arc(x,y,.65+brightness*1.5,0,Math.PI*2);ctx.fill()}
    let inner=ctx.createRadialGradient(0,0,0,0,0,R*.43);inner.addColorStop(0,"rgba(240,255,255,.97)");inner.addColorStop(.15,rgba(.92));inner.addColorStop(.4,rgba(.36));inner.addColorStop(1,rgba(0));ctx.fillStyle=inner;ctx.beginPath();ctx.arc(0,0,R*.43,0,Math.PI*2);ctx.fill();
    ctx.restore();
  }
  function frame(ms){if(ms-last>32){last=ms;for(const canvas of canvases)render(canvas,ms/1000)}window.requestAnimationFrame(frame)}
  window.requestAnimationFrame(frame);
}
async function init(){
  if(state.ready)return;state.ready=true;
  try{const d=await call("init");state.settings=d.settings;state.chats=d.chats;state.memory=d.memory;state.reminders=d.reminders||[];state.catalog=d.mcp_catalog||{};state.geminiKeySet=!!d.gemini_key_set;$("voiceStatus").textContent="Whisper: "+(d.voice.whisper?"Hazır":"Kurulu değil")+" · Piper: "+(d.voice.piper?"Hazır":"Kurulu değil");
  wire();syncToggles();startCoreAnimation();await selectChat(d.chats[0].id);connection();hardware();setInterval(hardware,5000);setInterval(poll,180);await call("runtime_start",state.chat)}catch(e){toast("Başlatma hatası: "+e.message,true)}
}
window.addEventListener("pywebviewready",init);
if(window.pywebview?.api)init();
