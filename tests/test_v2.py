import tempfile, unittest, threading, time
from pathlib import Path
from unittest.mock import patch, MagicMock
import numpy as np
import app, core
from voice import Segmenter,FRAME
from desktop import Terminal,youtube_intent,safe_web_url,random_youtube

class VoiceTests(unittest.TestCase):
    def test_vad_partial_then_silence_final(self):
        s=Segmenter(silence=.65,threshold=.014,partial=.6)
        frame=np.ones((FRAME,1),dtype=np.float32)*.055
        quiet=np.zeros_like(frame)
        events=[]
        for _ in range(15):events+=s.push(quiet,0)
        self.assertEqual(events,[])
        for _ in range(35):events+=s.push(frame,.055)
        self.assertIn("onset",[x[0] for x in events])
        self.assertIn("partial",[x[0] for x in events])
        for _ in range(25):events+=s.push(quiet,0)
        final=[x for x in events if x[0]=="final"]
        self.assertEqual(len(final),1)
        self.assertGreater(len(final[0][1]),30)
        self.assertFalse(s.active)
    def test_noise_not_submission(self):
        s=Segmenter()
        for _ in range(200):
            self.assertEqual(s.push(None,.005),[])
        self.assertFalse(s.active)
    def test_tiny_noise_burst_discarded(self):
        s=Segmenter(silence=.5)
        ev=[]
        for _ in range(3):ev+=s.push(None,.05)
        for _ in range(20):ev+=s.push(None,0)
        self.assertIn("discard",[x[0] for x in ev])
        self.assertNotIn("final",[x[0] for x in ev])

class DesktopTests(unittest.TestCase):
    def test_youtube_sample(self):
        self.assertEqual(youtube_intent("YouTube'dan rastgele bir video aç"),"random")
        self.assertEqual(youtube_intent("YouTube aç."),"home")
        self.assertIsNone(youtube_intent("YouTube'dan rastgele video açma"))
        self.assertIsNone(youtube_intent("YouTube nedir?"))
    def test_url_constraints(self):
        self.assertEqual(safe_web_url("https://www.youtube.com/"),"https://www.youtube.com/")
        for url in ["file:///C:/Windows","javascript:alert(1)","https://user:pass@example.com","data:text/html,abc"]:
            with self.assertRaises(ValueError):safe_web_url(url)
    def test_terminal_validation(self):
        self.assertEqual(Terminal.validate("Get-Date"),"Get-Date")
        for command in ["", " ", "bad\0command"]:
            with self.assertRaises(ValueError):Terminal.validate(command)
    def test_cancelled_youtube_no_browser(self):
        cancel=threading.Event();cancel.set()
        with patch("desktop.open_web") as browser,patch("desktop.subprocess.Popen") as process:
            self.assertTrue(random_youtube(cancel=cancel)["cancelled"])
        browser.assert_not_called();process.assert_not_called()
    def test_random_youtube_metadata_failure_opens_search(self):
        with patch("desktop.subprocess.Popen",side_effect=OSError("missing")),patch("desktop.open_web",side_effect=lambda url:{"opened_url":url}) as browser:
            r=random_youtube()
        self.assertFalse(r["exact_video"])
        self.assertTrue(browser.call_args.args[0].startswith("https://www.youtube.com/results?"))

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name)
        self.store=core.Store(root/"data");self.workspace=root/"workspace";self.workspace.mkdir()
        defaults={**core.DEFAULTS,"root":str(self.workspace),"voice":False}
        with patch.object(app,"DEFAULTS",defaults),patch.object(core,"DEFAULTS",defaults),patch.object(app,"Store",return_value=self.store):
            self.api=app.Api();self.store.save_settings({"voice":False});self.store.set_root(self.workspace)
        self.chat=self.store.new_chat();self.api.activate_chat(self.chat)
    def tearDown(self):self.temp.cleanup()
    def test_local_final_auto_sends(self):
        with patch.object(self.api,"_send",return_value={"ok":True}) as send:
            self.api._voice_event("final","Merhaba Jarvis")
            send.assert_called_once_with(self.chat,"Merhaba Jarvis",False,"voice")
    def test_remote_final_requires_external_confirmation(self):
        self.store.save_settings({"provider":"api","api_model":"test"})
        with patch.object(self.api,"_send") as send:
            self.api._voice_event("final","Merhaba")
            send.assert_not_called()
        self.assertTrue(any(e["kind"]=="remote_transcript" for e in self.api.poll()))
    def test_partial_not_sent(self):
        with patch.object(self.api,"_send") as send:
            self.api._voice_event("partial","Merha")
            send.assert_not_called()
        self.assertTrue(any(e["kind"]=="partial" for e in self.api.poll()))
    def test_shell_deny_does_not_execute(self):
        self.store.add_message(self.chat,"user","Get-Date")
        with patch("app.model_chat",return_value='{"tool":"powershell","args":{"command":"Get-Date"}}'),patch.object(self.api,"_ask",return_value=False),patch.object(self.api._terminal,"run") as run:
            self.api._run(self.chat,"Get-Date",self.store.settings(),"")
        run.assert_not_called()
    def test_shell_approval_execute_exact_command(self):
        self.store.add_message(self.chat,"user","Get-Date")
        with patch("app.model_chat",side_effect=['{"tool":"powershell","args":{"command":"Get-Date"}}','{"answer":"Tarih alındı."}']),patch.object(self.api,"_ask",return_value=True) as ask,patch.object(self.api._terminal,"run",return_value={"exit_code":0,"output":"OK","stopped":None}) as run:
            self.api._run(self.chat,"Get-Date",self.store.settings(),"")
        self.assertEqual(ask.call_args.args[1]["command"],"Get-Date")
        self.assertEqual(run.call_args.args[0],"Get-Date")
        self.assertTrue(any(e["kind"]=="terminal_start" for e in self.api.poll()))
    def test_shell_disabled(self):
        self.store.add_message(self.chat,"user","Get-Date")
        self.store.save_settings({"shell_enabled":False})
        with patch("app.model_chat",side_effect=['{"tool":"powershell","args":{"command":"Get-Date"}}','{"answer":"Terminal kapalı."}']),patch.object(self.api,"_ask") as ask,patch.object(self.api._terminal,"run") as run:
            self.api._run(self.chat,"Get-Date",self.store.settings(),"")
        ask.assert_not_called();run.assert_not_called()
    def test_youtube_direct_has_tool_path_without_model(self):
        text="YouTube'dan rastgele bir video aç"
        self.store.add_message(self.chat,"user",text)
        with patch("app.random_youtube",return_value={"exact_video":True,"title":"Örnek","opened_url":"https://www.youtube.com/watch?v=abcdefghijk"}) as yt,patch("app.model_chat") as model:
            self.api._run(self.chat,text,self.store.settings(),"")
        yt.assert_called_once();model.assert_not_called()
        self.assertIn("Örnek",self.store.messages(self.chat)[-1]["content"])
    def test_speed_setting_persistence(self):
        self.assertEqual(self.store.settings()["voice_speed"],1.25)
        s=self.store.save_settings({"voice_speed":3,"silence_ms":10,"sensitivity":100})
        self.assertEqual(s["voice_speed"],1.8)
        self.assertEqual(s["silence_ms"],500)
        self.assertEqual(s["sensitivity"],60)

if __name__=="__main__":unittest.main()
