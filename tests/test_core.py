import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import core
import app

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/"workspace"; self.root.mkdir()
        self.toolbox=core.Toolbox(self.root)
        self.store=core.Store(Path(self.tmp.name)/"data")
    def tearDown(self): self.tmp.cleanup()
    def test_exact_model(self):
        self.assertEqual(core.DEFAULTS["model"],"qwen3.5:4b-64k")
    def test_store(self):
        chat=self.store.new_chat();self.store.add_message(chat,"user","Merhaba");self.store.add_message(chat,"assistant","Selam")
        self.assertEqual(self.store.chats()[0]["title"],"Merhaba")
        self.assertEqual(len(self.store.messages(chat)),2)
        self.store.add_memory("Türkçe yaz");self.assertEqual(self.store.memory()[0]["content"],"Türkçe yaz")
        self.store.delete_chat(chat);self.assertEqual(self.store.messages(chat),[])
    def test_typed_settings(self):
        s=self.store.save_settings({"context":999999,"provider":"unknown","root":"unsafe","api_key":"secret"})
        self.assertEqual(s["context"],65536);self.assertEqual(s["provider"],"ollama")
        self.assertNotIn("api_key",s);self.assertNotEqual(s["root"],"unsafe")
    def test_path_traversal_and_devices(self):
        for path in ["../secret.txt","C:/secret.txt","/etc/passwd","file.txt:secret","NUL.txt","foo/../bar",".env","//remote/share.txt"]:
            with self.subTest(path=path),self.assertRaises(ValueError):self.toolbox.path(path)
    def test_safe_tools(self):
        self.toolbox.perform("write_file",{"path":"a.txt","content":"Merhaba"})
        self.assertEqual(self.toolbox.perform("read_file",{"path":"a.txt"})["text"],"Merhaba")
        self.assertEqual(self.toolbox.perform("search_files",{"query":"a.txt"})["matches"],["a.txt"])
        self.toolbox.perform("rename_file",{"path":"a.txt","destination":"b.txt"})
        self.assertTrue((self.root/"b.txt").exists())
        with self.assertRaises(ValueError):self.toolbox.perform("write_file",{"path":"x.bat","content":"echo no"})
        with self.assertRaises(ValueError):self.toolbox.perform("open_app",{"app":"cmd"})
    def test_escaping_symlink(self):
        outside=Path(self.tmp.name)/"secret.txt";outside.write_text("private")
        try: (self.root/"link.txt").symlink_to(outside)
        except OSError: self.skipTest("symlink unavailable")
        with self.assertRaises(ValueError):self.toolbox.perform("read_file",{"path":"link.txt"})
    def test_decision(self):
        self.assertEqual(core.decision('{"answer":"hey"}'),{"answer":"hey"})
        self.assertEqual(core.decision('{"tool":"list_files","args":{"path":"."}}')["tool"],"list_files")
        self.assertEqual(core.decision("plain text")["answer"],"plain text")
    def test_http_validation(self):
        self.assertEqual(core.api_base("https://example.com/v1/"),"https://example.com/v1")
        for base in ["http://example.com","https://user:pass@example.com","https://example.com?q=a"]:
            with self.assertRaises(ValueError):core.api_base(base)
    def test_model_request(self):
        with patch("core.request_json",return_value={"message":{"content":"ok"}}) as request:
            s=core.DEFAULTS.copy()
            self.assertEqual(core.model_chat(s,[{"role":"user","content":"hey"}],agent=True),"ok")
            self.assertEqual(request.call_args.args[0],"http://127.0.0.1:11434/api/chat")
            self.assertEqual(request.call_args.args[1]["model"],"qwen3.5:4b-64k")
            self.assertEqual(request.call_args.args[1]["format"],"json")
    def make_api(self):
        defaults={**core.DEFAULTS,"root":str(self.root),"voice":False}
        with patch.object(app,"DEFAULTS",defaults),patch.object(core,"DEFAULTS",defaults),patch.object(app,"Store",return_value=self.store):
            api=app.Api()
            self.store.save_settings({"voice":False})
            self.store.set_root(self.root)
        return api
    def test_agent_read_then_answer(self):
        api=self.make_api();chat=self.store.new_chat();self.store.add_message(chat,"user","list")
        responses=['{"tool":"list_files","args":{"path":"."}}','{"answer":"Bitti"}']
        with patch("app.model_chat",side_effect=responses) as mock:
            api._run(chat,"list",self.store.settings(),"")
        self.assertEqual(mock.call_count,2)
        self.assertEqual(self.store.messages(chat)[-1]["content"],"Bitti")
        self.assertTrue(any(x["kind"]=="activity" and x["phase"]=="done" for x in api.poll()))
    def test_deny_blocks_mutation(self):
        api=self.make_api();chat=self.store.new_chat()
        self.store.add_message(chat,"user","write")
        with patch("app.model_chat",return_value='{"tool":"write_file","args":{"path":"no.txt","content":"no"}}'),patch.object(api,"_ask",return_value=False):
            api._run(chat,"write",self.store.settings(),"")
        self.assertFalse((self.root/"no.txt").exists())
        self.assertIn("onay",self.store.messages(chat)[-1]["content"])
    def test_approval_allows_mutation(self):
        api=self.make_api();chat=self.store.new_chat();self.store.add_message(chat,"user","write")
        with patch("app.model_chat",side_effect=['{"tool":"write_file","args":{"path":"yes.txt","content":"yes"}}','{"answer":"Bitti"}']),patch.object(api,"_ask",return_value=True):
            api._run(chat,"write",self.store.settings(),"")
        self.assertEqual((self.root/"yes.txt").read_text(),"yes")
    def test_remote_excludes_local_context(self):
        api=self.make_api();chat=self.store.new_chat();self.store.add_message(chat,"user","secret old context");self.store.add_memory("secret memory")
        s=self.store.save_settings({"provider":"api","api_model":"some-model","api_base":"https://example.com/v1","voice":False})
        self.assertFalse(api.send(chat,"current",False)["ok"])
        with patch("app.model_chat",return_value="hello") as mock:
            api._run(chat,"current",s,"key")
        args=mock.call_args.args
        self.assertNotIn("secret",json.dumps(args[1]))
        self.assertIn("current",json.dumps(args[1]))
        self.assertFalse(mock.call_args.kwargs["agent"])
if __name__=="__main__":unittest.main()
