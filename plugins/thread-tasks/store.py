"""Private, per-thread storage. No project discovery or conversation log access."""
import datetime as dt
import json
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from view import LABEL, closed

ROOT = Path.home() / ".thread-tasks"
SECRET = re.compile(
    r"(?i)(?:\b(?:api[_ -]?key|password|secret|token|authorization)\s*[:=]\s*\S+"
    r"|\bbearer\s+\S+|\b(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-)[\w-]{10,}"
    r"|-----BEGIN [^-\n]*PRIVATE KEY-----|https?://[^/\s@:]+:[^/\s@]+@)"
)


class Invalid(Exception):
    """A safe message for the caller."""


def thread_path(meta):
    if not isinstance(meta, dict):
        raise Invalid("The host did not identify this chat.")
    turn = meta.get("x-codex-turn-metadata", {})
    ids = [v for v in (meta.get("threadId"), meta.get("thread_id"),
                       turn.get("thread_id") if isinstance(turn, dict) else None) if v is not None]
    if not ids or any(not isinstance(v, str) or v != ids[0] for v in ids):
        raise Invalid("A single chat ID from Codex is required.")
    try:
        identifier = UUID(ids[0])
    except ValueError:
        raise Invalid("Invalid chat ID.") from None
    if str(identifier) != ids[0].lower():
        raise Invalid("Invalid chat ID.")
    path = ROOT / (str(identifier) + ".json")
    if ROOT.is_symlink() or path.is_symlink() or path.with_suffix(".lock").is_symlink():
        raise Invalid("Task data cannot use symbolic links.")
    return path


def clean(value, limit=160, optional=False):
    if not isinstance(value, str) or len(value) > limit:
        raise Invalid(f"Use text up to {limit} characters.")
    value = " ".join(value.split())
    if not value and not optional:
        raise Invalid("Provide a short title or reason.")
    if SECRET.search(value):
        raise Invalid("Remove sensitive values from the task.")
    return value


def load(path):
    try:
        tasks = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(tasks, list):
        raise Invalid("Cannot read this task list.")
    for index, task in enumerate(tasks, 1):
        if task["id"] != index or type(task["group"]) is not int or not task["changes"]:
            raise Invalid("Invalid task history.")
        for event in task["changes"]:
            if event["state"] not in LABEL or not all(isinstance(event[k], str) for k in ("text", "note")):
                raise Invalid("Invalid task event.")
            dt.datetime.fromisoformat(event["at"])
    return tasks


@contextmanager
def writing(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        tasks = load(path)
        yield tasks
        body = json.dumps(tasks, ensure_ascii=False).encode("utf-8")
        f = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
        temp = Path(f.name)
        try:
            with f:
                f.write(body)
                f.flush()
                os.fsync(f.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def add(tasks, titles):
    if not isinstance(titles, list) or not 1 <= len(titles) <= 25:
        raise Invalid("Add between 1 and 25 tasks at a time.")
    titles = [clean(text) for text in titles]
    group = len(tasks) + 1
    for title in titles:
        event = dict(at=now(), state="open", text=title, note="")
        tasks.append(dict(id=len(tasks) + 1, group=group, changes=[event]))
    return tasks[group - 1:]


def update(tasks, name, args):
    i, version = args["id"], args["version"]
    if type(i) is not int or type(version) is not int or not 1 <= i <= len(tasks):
        raise Invalid("Check the task ID and version.")
    task = tasks[i - 1]
    changes = task["changes"]
    if len(changes) != version:
        raise Invalid("This task changed. Refresh and review its current state.")
    last = changes[-1]
    if name == "undo_tick":
        if len(changes) < 2 or last.get("source") != "tick":
            raise Invalid("No recent click to undo.")
        event = dict(changes[-2], source="undo")
    elif name == "set_task":
        done = args["done"]
        if type(done) is not bool or closed(task) == done:
            raise Invalid("Check the current task status.")
        event = dict(state="done" if done else "open", text=last["text"], note="", source="tick")
    else:
        state = args["state"]
        if state not in LABEL:
            raise Invalid("Unknown task status.")
        title = clean(args.get("title", last["text"]))
        note = args.get("note", last["note"] if state == last["state"] else "")
        event = dict(state=state, text=title, note=clean(note, 400, state not in ("later", "dropped")))
        if all(last[k] == event[k] for k in event):
            return [task]
    changes.append(dict(event, at=now()))
    return [task]
