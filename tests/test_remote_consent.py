"""Remote consent persists only for the exact text-chat API destination."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import app,core
from providers import remote_scope
from test_v3 import sample_frame

class RemoteConsentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        workspace=root/"workspace";workspace.mkdir()
        self.store=core.Store(root/"data")
        defaults={**core.DEFAULTS,"root":str(workspace),"voice":False}
        with patch.object(app,"DEFAULTS",defaults),patch.object(core,"DEFAULTS",defaults),patch.object(app,"Store",return_value=self.store):
            self.api=app.Api();self.store.save_settings({"voice":False})
            self.store.set_root(workspace)
        self.chat=self.store.new_chat();self.api.activate_chat(self.chat)
        self.store.save_settings({"provider":"api","api_model":"test-model","api_base":"https://example.com/v1"})
    def grant(self):
        route=self.api.preview_route("hello")
        with patch("app.threading.Thread"):
            r=self.api.send(self.chat,"hello",True,False,False,True,route["remote_scope"])
        self.assertTrue(r["ok"]);self.api._busy=False
        return route
    def test_remember_only_after_explicit_confirmation(self):
        route=self.api.preview_route("hello")
        self.assertTrue(route["confirm_remote"])
        with patch("app.threading.Thread") as worker:
            self.assertFalse(self.api.send(self.chat,"hello",False,False,False,True,route["remote_scope"])["ok"])
            self.assertFalse(self.api.send(self.chat,"hello",True,False,False,True,"stale")["ok"])
            worker.assert_not_called()
        self.assertEqual(self.store.settings()["remote_chat_grants"],[])
    def test_remember_survives_new_store_and_auto_text(self):
        route=self.grant()
        self.assertEqual(core.Store(self.store.data).settings()["remote_chat_grants"],[route["remote_scope"]])
        self.assertFalse(self.api.preview_route("another question")["confirm_remote"])
        with patch("app.threading.Thread") as worker:
            self.assertTrue(self.api.send(self.chat,"another question")["ok"])
            worker.assert_called_once()
    def test_scope_changes_are_not_implicitly_approved(self):
        self.grant()
        for settings in ({"api_model":"another"},{"api_model":"test-model","api_base":"https://other.example/v1"},{"provider":"gemini"}):
            self.store.save_settings(settings)
            self.assertTrue(self.api.preview_route("new destination")["confirm_remote"])
    def test_scope_cannot_be_set_through_regular_settings(self):
        scope=remote_scope(self.store.settings())
        self.store.save_settings({"remote_chat_grants":[scope]})
        self.assertTrue(self.api.preview_route("hello")["confirm_remote"])
    def test_reset_reinstates_consent(self):
        self.grant()
        self.assertTrue(self.api.reset_remote_chat_grants()["ok"])
        self.assertTrue(self.api.preview_route("hello")["confirm_remote"])
    def test_voice_auto_sends_with_remembered_scope(self):
        self.grant()
        with patch.object(self.api,"_send",return_value={"ok":True}) as send:
            self.api._voice_event("final","Merhaba")
            send.assert_called_once_with(self.chat,"Merhaba",False,"voice")
        self.assertFalse(any(e["kind"]=="remote_transcript" for e in self.api.poll()))
    def test_screen_still_requires_separate_consent(self):
        self.grant()
        s=self.store.settings()
        with patch.object(self.api,"_ask",return_value=False) as ask,patch.object(self.api._computer,"observe",return_value=sample_frame()),patch("app.model_chat") as model:
            self.api._run(self.chat,"Ekranımı incele",s,"test")
        self.assertEqual(ask.call_args.args[0],"share_screen")
        model.assert_not_called()

if __name__=="__main__":unittest.main()
