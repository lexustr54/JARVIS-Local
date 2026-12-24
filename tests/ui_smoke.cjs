const fs=require("fs"),vm=require("vm"),assert=require("assert"),path=require("path");
const ui=path.resolve(__dirname,"../ui");
const html=fs.readFileSync(path.join(ui,"index.html"),"utf8");
class Node {
  constructor(){this.children=[];this.cl=new Set();this.className="";this.textContent="";this.value="";this.checked=false;this.disabled=false;this.style={};this.dataset={};this.open=false;this.classList={toggle:(k,v)=>{if(v===undefined)v=!this.cl.has(k);if(v)this.cl.add(k);else this.cl.delete(k);return v},add:(k)=>this.cl.add(k),remove:(k)=>this.cl.delete(k),contains:(k)=>this.cl.has(k)}}
  replaceChildren(...x){this.children=x}
  append(...x){this.children.push(...x)}
  addEventListener(){} querySelector(){return null} focus(){} remove(){} removeAttribute(k){delete this[k]} showModal(){this.open=true} close(){this.open=false}
}
const elements=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Node()]));
const shell=new Node();const nav=["chat","vision","terminal","memory","tasks","plugins","settings"].map(p=>{const n=new Node();n.dataset.page=p;return n});
const settings={provider:"ollama",model:"qwen3.5:4b-64k",context:8192,root:"C:/workspace",language:"tr",api_base:"https://api.openai.com/v1",api_model:"",agent:true,voice:true,auto_listen:true,voice_speed:1.25,silence_ms:850,sensitivity:14,overlay:true,shell_enabled:true,vision_enabled:true,computer_enabled:true,remote_agent:true,approval_mode:"critical",profile:"general",gemini_model:"gemini-helium",capture_mode:"window",gemini_thinking:"LOW",mcp_config:"{}"};
let events=[],calls=[],sendArgs=[],mockRoute=null,messages=[],chats=[{id:"one",title:"Yeni sohbet"}],mem=[];
const api={
init:async()=>({settings,chats,memory:mem,voice:{whisper:true,piper:true}}),
activate_chat:async()=>({ok:true}),runtime_start:async()=>{events.push({kind:"mic_state",active:true},{kind:"overlay",active:true},{kind:"status",state:"listening",text:"Dinlemeye hazır"});return {ok:true}},
load_chat:async()=>messages,chats:async()=>chats,list_models:async()=>({ok:true,models:["qwen3.5:4b-64k"]}),poll:async()=>{let a=events;events=[];return a},
preview_route:async(text,screen)=>mockRoute||({provider:"ollama",model:settings.model,remote:false,screen}),hardware:async()=>({ok:true,cpu:10,ram:20,gpu:null}),send:async(id,text,...rest)=>{sendArgs.push(rest);calls.push(["send",text]);events.push({kind:"user",chat:id,text},{kind:"answer",chat:id,text:"Yanıt"},{kind:"status",state:"listening",text:"Dinlemeye hazır"});return {ok:true}},
terminal_send:async(cmd)=>{calls.push(["terminal",cmd]);events.push({kind:"terminal_start",command:cmd,origin:"manual",cwd:"C:/Users/user"},{kind:"terminal_output",text:"OK"},{kind:"terminal_end",result:0},{kind:"status",state:"listening",text:"Dinlemeye hazır"});return {ok:true}},
save_settings:async(d)=>({ok:true,settings:{...settings,...d}}),mic_set:async(active)=>({ok:true,active,settings:{...settings,auto_listen:active}}),
overlay_set:async(active)=>({ok:true,active}),add_memory:async(content)=>({ok:true,memory:[{id:"m",content}]}),approve:async()=>({ok:true}),stop:async()=>({ok:true})
};
const c=vm.createContext({console,document:{getElementById:id=>elements[id],createElement:()=>new Node(),createTextNode:s=>s,addEventListener(){},querySelectorAll:s=>s===".nav"?nav:[],querySelector:()=>shell,body:new Node()},window:{pywebview:{api},addEventListener(){},innerWidth:1420},navigator:{},setTimeout:()=>1,clearTimeout(){},setInterval:()=>1,confirm:()=>true});
vm.runInContext(fs.readFileSync(path.join(ui,"app.js"),"utf8"),c);
const tick=()=>new Promise(r=>setImmediate(r));const run=expr=>vm.runInContext(expr,c);
(async()=>{await tick();await tick();await run("poll()");assert.equal(elements.connectionText.textContent,"Ollama bağlı");assert.equal(elements.micBadge.textContent,"MİK. AÇIK");assert(elements.overlayToggle.classList.contains("active"));
 events.push({kind:"status",state:"recording",text:"Seni dinliyorum"},{kind:"partial",text:"Merhaba"});await run("poll()");assert.equal(elements.partialText.textContent,"Merhaba");
 events.push({kind:"user",chat:"one",text:"Merhaba",source:"voice"},{kind:"answer",chat:"one",text:"Merhaba dostum"},{kind:"status",state:"listening",text:"Dinlemeye hazır"});await run("poll()");assert.equal(elements.conversation.children.length,2);
 elements.prompt.value="Sistem durumu";await run("sendRequest()");await run("poll()");assert.deepEqual(calls[0],["send","Sistem durumu"]);assert.equal(elements.conversation.children.length,4);
 run("showPage('terminal')");elements.terminalInput.value="Get-Date";await run("terminalRun()");await run("poll()");assert(elements.terminalOutput.textContent.includes("Get-Date"));assert(elements.terminalOutput.textContent.includes("OK"));
 run("showPage('settings')");assert.equal(elements.model.value,"qwen3.5:4b-64k");assert.equal(elements.voiceSpeed.value,1.25);assert.equal(elements.approvalMode.value,"critical");
 events.push({kind:"screen",image:"data:image/jpeg;base64,dGVzdA==",metadata:{title:"Notepad",full_size:[100,100],controls:[]}});await run("poll()");assert.equal(elements.screenTitle.textContent,"Notepad");
 events.push({kind:"approval",tool:"computer_click",token:"tok",root:"Notepad",args:{x:"10",y:"20"},preview:{image:"data:image/jpeg;base64,dGVzdA==",x:10,y:20}});await run("poll()");assert(elements.approvalDialog.open);events.push({kind:"approval_end"});await run("poll()");assert(!elements.approvalDialog.open);
 mockRoute={provider:"gemini",model:"gemini-helium",remote:true,confirm_remote:true,remote_scope:"scope-gemini"};
 elements.prompt.value="Merhaba API";await run("sendRequest()");assert(elements.remoteDialog.open);assert(elements.remoteDetails.textContent.includes("Google Gemini"));
 await elements.rememberRemote.onclick();await run("poll()");assert.equal(sendArgs.at(-1)[3],true);assert.equal(sendArgs.at(-1)[4],"scope-gemini");
 mockRoute={...mockRoute,confirm_remote:false};elements.prompt.value="Devam";await run("sendRequest()");await run("poll()");assert(!elements.remoteDialog.open);assert.deepEqual(calls.at(-1),["send","Devam"]);
 await run("mic()");assert.equal(elements.micBadge.textContent,"MİK. KAPALI");
 console.log("JS UI logic smoke test passed (synthetic DOM and native bridge): automatic transcript, voice chat, manual chat, terminal, speed, microphone, overlay, screen preview, approval dialog, Gemini consent and remembered text-chat consent.");
})().catch(e=>{console.error(e);process.exitCode=1})
