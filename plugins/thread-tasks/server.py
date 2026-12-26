"""Thread Tasks. A local MCP server launched by the host over stdio."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import store
from view import LABEL, view

VERSION = json.loads((HERE / "plugin.json").read_text(encoding="utf-8"))["version"]
RESOURCE = dict(uri="ui://thread-tasks/panel.html", name="Thread Tasks", mimeType="text/html;profile=mcp-app")
APP = {"ui": {"visibility": ["app"]}}
ENTRY = {"ui": {"resourceUri": RESOURCE["uri"]}, "openai/ui": {"entrypoints": [{"type": "thread"}]}}
WRITES = {"add_tasks", "update_task", "set_task", "undo_tick"}
POSITIVE = {"type": "integer", "minimum": 1}
TITLE = {"type": "string", "minLength": 1, "maxLength": 160}
TARGET = {"id": POSITIVE, "version": POSITIVE}


def tool(name, title, description, props, meta=None, optional=()):
    schema = dict(type="object", properties=props, additionalProperties=False,
                  required=[key for key in props if key not in optional])
    return dict(name=name, title=title, description=description, inputSchema=schema, _meta=meta or {},
                annotations=dict(readOnlyHint=name not in WRITES, destructiveHint=False, openWorldHint=False))


TOOLS = [
    tool("show_tasks", "Thread Tasks", "Open the task panel and history for the current chat.", {}, ENTRY),
    tool("list_tasks", "Review tasks", "Read task IDs, versions, titles, notes and current states for this chat.", {}),
    tool("add_tasks", "Add tasks", "Save a group of short task titles from one request in this chat. Omit secrets.",
         {"titles": dict(type="array", items=TITLE, minItems=1, maxItems=25)}),
    tool("update_task", "Update task", "Change one task by ID and version. Include a reason for later or dropped.",
         dict(TARGET, state=dict(type="string", enum=list(LABEL)), title=TITLE,
              note=dict(type="string", maxLength=400)), optional=("title", "note")),
    tool("refresh_tasks", "Refresh tasks", "Read changes for the visible panel.", {"revision": {"type": "string"}}, APP),
    tool("set_task", "Toggle task", "Complete or reopen one task.", dict(TARGET, done={"type": "boolean"}), APP),
    tool("undo_tick", "Undo click", "Restore the state before the latest click on one task.", TARGET, APP),
]


def widget():
    html = (HERE / "panel.html").read_text(encoding="utf-8")
    script = (HERE / "panel.js").read_text(encoding="utf-8").replace("@version", VERSION)
    meta = {"ui": {"csp": {"connectDomains": [], "resourceDomains": []}},
            "openai/ui": {"availableDisplayModes": ["fullscreen"], "preferredDisplayMode": "fullscreen"}}
    return dict(uri=RESOURCE["uri"], mimeType=RESOURCE["mimeType"], _meta=meta,
                text=html.replace("</html>", f"<script>{script}</script></html>"))


# Keep the resource in memory if a plugin upgrade replaces the installation directory.
WIDGET = widget()


def message(text, **extra):
    return dict(content=[dict(type="text", text=text)], **extra)


def summary(tasks):
    rows = []
    for item in tasks:
        changes = item["changes"]
        c = changes[-1]
        rows.append(dict(id=item["id"], version=len(changes), state=c["state"], title=c["text"], note=c["note"]))
    return message(json.dumps(dict(tasks=rows), ensure_ascii=False))


def call(params):
    name = params["name"]
    args = params.get("arguments", {})
    spec = next((t["inputSchema"] for t in TOOLS if t["name"] == name), None)
    if (not spec or not isinstance(args, dict)
            or not set(spec["required"]) <= args.keys() <= spec["properties"].keys()):
        raise store.Invalid("Check the tool name and arguments.")
    path = store.thread_path(params.get("_meta"))
    if name in WRITES:
        with store.writing(path) as tasks:
            if name == "add_tasks":
                changed = store.add(tasks, args["titles"])
            else:
                changed = store.update(tasks, name, args)
        if name in ("add_tasks", "update_task"):
            return summary(changed)
    else:
        tasks = store.load(path)
    if name == "list_tasks":
        return summary(tasks)
    # Each change appends one event. The revision describes exactly the snapshot we read.
    revision = str(sum(len(t["changes"]) for t in tasks))
    if name == "refresh_tasks":
        if not isinstance(args["revision"], str):
            raise store.Invalid("Check the revision.")
        if args["revision"] == revision:
            return message("No changes.", _meta={"thread-tasks/unchanged": True})
    data = dict(view(tasks), revision=revision)
    return message(f'{data["count"]} closed.', _meta={"thread-tasks/view": data})


def dispatch(method, params):
    if method == "initialize":
        version = params.get("protocolVersion")
        if version not in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"):
            version = "2025-11-25"
        return dict(protocolVersion=version, capabilities=dict(tools={}, resources={}),
                    serverInfo=dict(name="thread_tasks", version=VERSION))
    if method == "ping":
        return {}
    if method == "tools/list":
        return dict(tools=TOOLS)
    if method == "resources/list":
        return dict(resources=[RESOURCE])
    if method == "resources/templates/list":
        return dict(resourceTemplates=[])
    if method == "resources/read" and params.get("uri") == RESOURCE["uri"]:
        return dict(contents=[WIDGET])
    if method == "tools/call":
        try:
            return call(params)
        except store.Invalid as exc:
            return message(str(exc), isError=True)
        except (ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, OverflowError, RecursionError):
            return message("Could not read or save this task list. Check the inputs and local storage.", isError=True)
    raise LookupError


def main():
    for line in sys.stdin.buffer:
        reply = dict(jsonrpc="2.0", id=None)
        try:
            req = json.loads(line)
            if "id" not in req:
                continue
            reply["id"] = req["id"]
            reply["result"] = dispatch(req["method"], req.get("params", {}))
        except (ValueError, RecursionError):
            reply["error"] = dict(code=-32700, message="Parse error")
        except (TypeError, KeyError, AttributeError):
            reply["error"] = dict(code=-32602, message="Invalid parameters")
        except LookupError:
            reply["error"] = dict(code=-32601, message="Method or resource unavailable")
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
