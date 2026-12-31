"""Exercise the copied worker and hook using local substitutes for host services."""

import json
import os
import pathlib
import sys
import unittest.mock

sys.path.insert(0, str(pathlib.Path(sys.argv[1]).parent))
import watch

thread = "11111111-1111-4111-8111-111111111111"
other = "22222222-2222-4222-8222-222222222222"
home = pathlib.Path(os.environ["CODEX_HOME"])
calls = home.parent / "queue.jsonl"
cli = home.parent / "fake codex"
cli.write_text(
    "#!/usr/bin/env python3\n"
    "import json, pathlib, sys\n"
    "if sys.argv[1:] == ['queue', '--help']:\n"
    "    print('--thread --message --resume')\n"
    "else:\n"
    "    with pathlib.Path(__file__).with_name('queue.jsonl').open('a') as f:\n"
    "        print(json.dumps(sys.argv[1:]), file=f)\n"
)
cli.chmod(0o700)


def submit(prompt, session=thread):
    return watch.hook(store, {"session_id": session, "hook_event_name": "UserPromptSubmit", "prompt": prompt})


def run_inline(record, folder, environment):
    # Running immediately avoids any dependency on the system service manager.
    watch.worker(store, manager, record["id"])


manager = unittest.mock.Mock(backend="systemd", domain="")
manager.service.side_effect = lambda generation: "test-" + generation
manager.start.side_effect = run_inline
store = watch.Store(home)
try:
    store.activate(thread)
    assert submit("first request") is None
    args = watch.parser().parse_args(["start", "--label", "demo", "--after", "0.1s", "--codex", str(cli)])
    definition = watch.build_spec(args)
    with unittest.mock.patch.object(watch, "hook_inventory", return_value={"state": "needs-review"}):
        try:
            watch.arm(store, manager, thread, definition)
        except watch.ReadinessError:
            pass
        else:
            raise AssertionError("Untrusted hooks must prevent a launch")
        manager.start.assert_not_called()
        assert not calls.exists()

    with unittest.mock.patch.object(watch, "hook_inventory", return_value={"state": "unknown"}), unittest.mock.patch.object(watch, "notify", return_value=None):
        armed = watch.arm(store, manager, thread, definition)
        record = store.run(armed["id"])
        assert record["phase"] == "queued" and record["complete"]
        argv, = [json.loads(line) for line in calls.read_text().splitlines()]
        assert argv == ["queue", "--thread", thread, "--message", record["prompt"], "--resume"]
        event = json.loads(record["prompt"])
        assert event["id"] == armed["id"] and event["trigger"] == "deadline"
        assert submit(record["prompt"], other)["decision"] == "block"
        assert submit(record["prompt"]) is None
        assert submit(record["prompt"])["decision"] == "block"

        next_run = watch.arm(store, manager, thread, json.loads(store.chat(thread)["definition"]))
        pending = store.run(next_run["id"])["prompt"]
        assert next_run["id"] != armed["id"]
        assert submit("new request") is None
        assert not store.current(thread, next_run["id"])
        assert submit(pending)["decision"] == "block"
        assert len(calls.read_text().splitlines()) == 2
finally:
    store.close()
