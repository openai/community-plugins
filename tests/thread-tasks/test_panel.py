"""Test the installed interface with synthetic chats and a disposable home."""
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins/thread-tasks"


class ThreadTasks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.chat = str(uuid.uuid4())
        self.meta = {"x-codex-turn-metadata": {"thread_id": self.chat}}
        self.env = dict(HOME=temp.name, USERPROFILE=temp.name, PATH=os.environ["PATH"])
        self.serial = 0
        self.proc = self.start()

    def start(self):
        proc = subprocess.Popen([sys.executable, "-I", "-B", str(PLUGIN / "server.py")],
                                env=self.env, cwd=self.home, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(self.stop, proc)
        return proc

    def stop(self, proc):
        proc.stdin.close()
        proc.wait(timeout=5)
        proc.stdout.close()
        self.assertEqual(proc.returncode, 0)

    def rpc(self, method, proc=None, **params):
        proc = proc or self.proc
        self.serial += 1
        req = dict(jsonrpc="2.0", method=method, params=params, id=self.serial)
        proc.stdin.write(json.dumps(req) + "\n")
        proc.stdin.flush()
        reply = json.loads(proc.stdout.readline())
        self.assertEqual(reply["id"], self.serial)
        return reply["result"]

    def call(self, name, meta=None, fail=False, proc=None, **args):
        r = self.rpc("tools/call", proc=proc, name=name, arguments=args, _meta=self.meta if meta is None else meta)
        self.assertEqual(bool(r.get("isError")), fail, r["content"])
        return r

    def rows(self, **kwargs):
        return json.loads(self.call("list_tasks", **kwargs)["content"][0]["text"])["tasks"]

    def view(self, **kwargs):
        return self.call("show_tasks", **kwargs)["_meta"]["thread-tasks/view"]

    def test_metadata_and_shared_ui(self):
        version = self.rpc("initialize")["serverInfo"]["version"]
        for file in ["plugin.json", ".codex-plugin/plugin.json"]:
            manifest = json.loads((PLUGIN / file).read_text())
            self.assertEqual(manifest["version"], version)
            self.assertEqual(manifest["name"], PLUGIN.name)
        tools = {t["name"]: t for t in self.rpc("tools/list")["tools"]}
        for name in ["add_tasks", "set_task", "update_task", "undo_tick"]:
            self.assertFalse(tools[name]["annotations"]["readOnlyHint"])
        entry = tools["show_tasks"]["_meta"]
        self.assertEqual(entry["openai/ui"]["entrypoints"], [{"type": "thread"}])
        self.call("add_tasks", titles=["Private title"])
        widget = self.rpc("resources/read", uri=entry["ui"]["resourceUri"])["contents"][0]
        self.assertEqual(widget["mimeType"], "text/html;profile=mcp-app")
        self.assertNotIn("Private title", widget["text"])
        self.assertNotIn(self.chat, widget["text"])
        self.assertIn("ui/initialize", widget["text"])
        self.assertEqual(widget["_meta"]["ui"]["csp"]["connectDomains"], [])

    def test_separate_chat_and_restart(self):
        self.call("add_tasks", titles=["First", "Second"])
        second = self.start()
        self.assertEqual(self.rows(proc=second)[1]["title"], "Second")
        self.assertEqual(self.rows(meta={"threadId": str(uuid.uuid4())}), [])
        self.assertEqual(self.rows(meta={"threadId": self.chat}), self.rows())
        state = self.home / ".thread-tasks" / (self.chat + ".json")
        if os.name != "nt":
            self.assertEqual(state.stat().st_mode & 0o077, 0)
        self.assertFalse(list(self.home.rglob("*.html")))

    def test_empty_then_first_task_and_refresh(self):
        rev = self.view()["revision"]
        self.assertTrue(self.call("refresh_tasks", revision=rev)["_meta"]["thread-tasks/unchanged"])
        self.call("add_tasks", titles=["First", "Second"])
        self.call("add_tasks", titles=["Third"])
        v = self.call("refresh_tasks", revision=rev)["_meta"]["thread-tasks/view"]
        self.assertEqual(v["groups"].count("data-group="), 2)
        self.assertLess(v["groups"].index("Third"), v["groups"].index("Second"))
        self.assertEqual(v["count"], "0 of 3")

    def test_history_undo_and_conflicts(self):
        self.call("add_tasks", titles=["Book demo"])
        self.call("update_task", id=1, version=1, state="later", note="Waiting for a date")
        self.call("set_task", id=1, version=2, done=True)
        self.assertEqual(self.view()["progress"], 1)
        self.call("undo_tick", id=1, version=3)
        self.assertEqual(self.rows()[0]["note"], "Waiting for a date")
        self.call("update_task", id=1, version=4, state="doing", title="Schedule demo")
        self.call("update_task", id=1, version=5, state="done", note="Calendar checked")
        self.call("undo_tick", id=1, version=3, fail=True)
        self.call("set_task", id=1, version=4, done=True, fail=True)
        groups = self.view()["groups"]
        for label in ["Schedule demo", "Book demo", "Calendar checked", "Restored"]:
            self.assertIn(label, groups)
        self.assertEqual(self.rows()[0]["state"], "done")

    def test_conflicting_unsafe_and_missing_ids(self):
        for meta in [{}, {"thread_id": "../test"}, {"threadId": 1}, dict(self.meta, threadId=str(uuid.uuid4()))]:
            self.call("add_tasks", meta=meta, titles=["Unexpected"], fail=True)
        self.call("add_tasks", threadId=self.chat, titles=["Unexpected"], fail=True)
        self.call("list_tasks", path="/tmp", fail=True)
        self.assertFalse((self.home / ".thread-tasks").exists())

    def test_sensitive_values_and_invalid_batches(self):
        for titles in [[], ["first", ""], ["z" * 161], ["password: example"], [0], ["a"] * 26]:
            self.call("add_tasks", titles=titles, fail=True)
        self.assertEqual(self.rows(), [])
        self.call("add_tasks", titles=["Safe"])
        for args in [dict(state="later"), dict(state="unknown"), dict(state="done", note="token=example")]:
            self.call("update_task", id=1, version=1, fail=True, **args)
        self.call("set_task", id=True, version=1, done=True, fail=True)
        self.assertEqual(self.rows()[0]["version"], 1)

    def test_markup_and_corrupt_storage(self):
        self.call("add_tasks", titles=["<script>alert(1)</script>"])
        self.call("update_task", id=1, version=1, state="doing", note="<img src=x>")
        groups = self.view()["groups"]
        self.assertNotIn("<script>", groups)
        self.assertIn("&lt;img src=x&gt;", groups)
        state = self.home / ".thread-tasks" / (self.chat + ".json")
        state.write_text("{broken")
        self.call("add_tasks", titles=["Another"], fail=True)
        self.assertEqual(state.read_text(), "{broken")

    @unittest.skipIf(os.name == "nt", "Creating a link may require Windows privileges")
    def test_refuses_linked_state(self):
        target = self.home / "outside"
        target.mkdir()
        (self.home / ".thread-tasks").symlink_to(target, target_is_directory=True)
        self.call("add_tasks", titles=["Unexpected"], fail=True)
        self.assertEqual(list(target.iterdir()), [])
