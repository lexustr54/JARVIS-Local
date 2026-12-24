import json,time,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timedelta
from types import SimpleNamespace
import app,core
from approvals import requires_approval
from providers import choose_route,gemini_chat,gemini_models,openai_payload,model_id
from vision import Frame,Computer,screen_intent
from extras import search_documents,wake_text,Reminders

def sample_frame():
    return Frame("frame-one",100,200,1000,500,1000,500,"dGVzdA==",7,"Notepad",(100,200,1100,700),time.monotonic(),[
        {"id":"1","name":"Search","type":"Button","x":500,"y":100},
        {"id":"2","name":"Delete","type":"Button","x":600,"y":100},
        {"id":"3","name":"Home","type":"TabItem","x":100,"y":100}])

class ProviderTests(unittest.TestCase):
    def test_routes(self):
        s={**core.DEFAULTS,"provider":"auto"}
        self.assertEqual(choose_route(s,"Detaylı analiz yap",False,True)[1]["provider"],"gemini")
        for text,screen,ready,force in [("Detaylı analiz yap",True,True,False),("Yerel analiz",False,True,False),("Detaylı analiz yap",False,False,False),("Detaylı analiz yap",False,True,True),("Merhaba",False,True,False)]:
            self.assertEqual(choose_route(s,text,screen,ready,force)[1]["provider"],"ollama")
    def test_gemini_transport(self):
        messages=[{"role":"system","content":"test"},{"role":"user","content":"Ekran","images":["dGVzdA=="]}]
        cfg={**core.DEFAULTS,"gemini_model":"gemini-4-hydrogen"}
        def request(url,payload,**kw):
            self.assertIn("gemini-4-hydrogen:generateContent",url)
            self.assertNotIn("secret",url);self.assertEqual(kw["extra_headers"]["x-goog-api-key"],"secret")
            self.assertEqual(payload["contents"][0]["parts"][1]["inlineData"]["data"],"dGVzdA==")
            self.assertEqual(payload["generationConfig"]["responseMimeType"],"application/json")
            return {"candidates":[{"content":{"parts":[{"text":"private","thought":True},{"text":"visible"}]}}]}
        self.assertEqual(gemini_chat(cfg,messages,"secret",True,request),"visible")
        self.assertIn("image_url",openai_payload({**cfg,"api_model":"vision"},messages)["messages"][1]["content"][1])
        with self.assertRaises(ValueError):model_id("https://evil")
    def test_discovery(self):
        result=gemini_models("secret",lambda *a,**k:{"models":[{"name":"models/gemini-helium","supportedGenerationMethods":["generateContent"]},{"name":"models/other","supportedGenerationMethods":["embedContent"]}]})
        self.assertEqual(result,["gemini-helium"])

class ApprovalTests(unittest.TestCase):
    def test_modes(self):
        for mode in ("always","critical","relaxed"):
            for tool in ("powershell","trash_file","rename_file","mcp_call","share_screen","share_result"):
                self.assertTrue(requires_approval(mode,tool,{}))
        self.assertTrue(requires_approval("always","read_file",{}))
        self.assertFalse(requires_approval("critical","read_file",{}))
        self.assertTrue(requires_approval("critical","create_folder",{}))
        self.assertFalse(requires_approval("relaxed","create_folder",{}))
    def test_computer(self):
        c=Computer();c.frame=sample_frame()
        self.assertTrue(requires_approval("relaxed","computer_click",{"control_id":"2"},computer=c))
        self.assertTrue(requires_approval("relaxed","computer_click",{"x":"500","y":"500"},computer=c))
        self.assertFalse(requires_approval("relaxed","computer_click",{"control_id":"1"},computer=c))
        self.assertTrue(requires_approval("critical","computer_click",{"control_id":"1"},computer=c))
        self.assertFalse(requires_approval("critical","computer_click",{"control_id":"3"},computer=c))
        self.assertTrue(requires_approval("relaxed","computer_key",{"keys":"enter"},computer=c))
    def test_file_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            t=core.Toolbox(d)
            self.assertFalse(requires_approval("relaxed","write_file",{"path":"new.txt"},toolbox=t))
            (Path(d)/"new.txt").write_text("old")
            self.assertTrue(requires_approval("relaxed","write_file",{"path":"new.txt"},toolbox=t))
    def test_frame(self):
        f=sample_frame();self.assertEqual(f.point(0,0),(100,200));self.assertEqual(f.point(1000,1000),(1099,699))
        c=Computer();c.frame=f
        self.assertEqual(c.validate("computer_click",{"frame_id":f.id,"control_id":"1"}),f)
        with self.assertRaises(ValueError):c.validate("computer_click",{"frame_id":"other","control_id":"1"})
        with self.assertRaises(ValueError):c.validate("computer_click",{"frame_id":f.id,"x":"2000","y":"0"})
        f.timestamp-=200
        with self.assertRaises(ValueError):c.validate("computer_key",{"frame_id":f.id,"keys":"tab"})
        self.assertTrue(screen_intent("Ekranımda ne yazıyor, bak"))
        self.assertFalse(screen_intent("Merhaba"))

class ExtraTests(unittest.TestCase):
    def test_wake(self):
        self.assertEqual(wake_text("Merhaba",True,0,now=10),("",0))
        self.assertEqual(wake_text("Hey JARVIS, merhaba",True,0,now=10),("merhaba",22))
    def test_retrieval(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"not.txt").write_text("Proje Jarvis için bütçe")
            data=search_documents(p,"Jarvis proje")
            self.assertEqual(data["matches"][0]["path"],"not.txt")
    def test_reminders(self):
        with tempfile.TemporaryDirectory() as d:
            r=Reminders(Path(d)/"db.sqlite");items=r.add("Test",(datetime.now()+timedelta(seconds=90)).isoformat())
            self.assertEqual(len(items),1);self.assertEqual(r.due(),[]);self.assertEqual(r.delete(items[0]["id"]),[])

class ScreenFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name);self.store=core.Store(root/"data");self.workspace=root/"workspace";self.workspace.mkdir()
        defaults={**core.DEFAULTS,"root":str(self.workspace),"voice":False}
        with patch.object(app,"DEFAULTS",defaults),patch.object(core,"DEFAULTS",defaults),patch.object(app,"Store",return_value=self.store):
            self.api=app.Api();self.store.save_settings({"voice":False});self.store.set_root(self.workspace)
        self.chat=self.store.new_chat();self.api.activate_chat(self.chat)
        self.store.add_message(self.chat,"user","Ekranımı incele")
    def tearDown(self):self.temp.cleanup()
    def test_local_screen(self):
        with patch.object(self.api._computer,"observe",return_value=sample_frame()),patch("app.model_chat",return_value='{"answer":"Notepad açık"}') as model:
            self.api._run(self.chat,"Ekranımı incele",self.store.settings(),"")
        self.assertTrue(any(x.get("images")==["dGVzdA=="] for x in model.call_args.args[1]))
        self.assertNotIn("dGVzdA==",json.dumps(self.store.messages(self.chat)))
    def test_always_denies_screen(self):
        s={**self.store.settings(),"approval_mode":"always"}
        with patch.object(self.api,"_ask",return_value=False),patch.object(self.api._computer,"observe") as capture,patch("app.model_chat") as model:
            self.api._run(self.chat,"Ekranımı incele",s,"")
        capture.assert_not_called();model.assert_not_called()
    def test_remote_denies_screen(self):
        s={**self.store.settings(),"provider":"gemini"}
        with patch.object(self.api,"_ask",return_value=False) as ask,patch.object(self.api._computer,"observe",return_value=sample_frame()),patch("app.model_chat") as model:
            self.api._run(self.chat,"Ekranımı incele",s,"secret")
        model.assert_not_called();self.assertEqual(ask.call_args.args[0],"share_screen")
    def test_remote_result_consent(self):
        (self.workspace/"local.txt").write_text("private local document")
        s={**self.store.settings(),"provider":"gemini"}
        with patch("app.model_chat",return_value='{"tool":"read_file","args":{"path":"local.txt"}}') as model,patch.object(self.api,"_ask",return_value=False) as ask:
            self.api._run(self.chat,"Dosyayı oku",s,"secret")
        self.assertEqual(model.call_count,1);self.assertEqual(ask.call_args.args[0],"share_result")
        self.assertIn("private local document",ask.call_args.args[1]["data"])

if __name__=="__main__":unittest.main()
