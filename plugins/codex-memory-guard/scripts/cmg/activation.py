"""Current-user activation for the packaged Windows Codex desktop app."""
from __future__ import annotations

import csv
import ctypes as c
import hashlib
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from ctypes import wintypes as w
from pathlib import Path
from xml.sax.saxutils import escape

from . import DEFAULT_STATE_DIR_NAME, PLUGIN_NAME
from . import MARKETPLACE_NAME, desktop_entry
from .installer import default_agents_plugins_dir
from .toml_edit import default_codex_dir
from .windows import APP_ID, kernel

CHANNEL = "Microsoft-Windows-AppModel-Runtime/Admin"
QUERY = f"*[System[EventID=201] and EventData[Data[@Name='ApplicationName']='{APP_ID}']]"
NAMESPACE = "http://schemas.microsoft.com/windows/2004/02/mit/task"
MARKER = "Codex Memory Guard desktop activation"
SYSTEM = Path(os.environ["SystemRoot"]) / "System32"
SCHEDULER = SYSTEM / "schtasks.exe"


def user_sid():
    result = subprocess.check_output([SYSTEM / "whoami.exe", "/user", "/fo", "csv", "/nh"],
                                     creationflags=subprocess.CREATE_NO_WINDOW)
    sid = next(csv.reader([result.decode("ascii", errors="ignore").strip()]))[1]
    if not sid.startswith("S-1-") or not sid[2:].replace("-", "").isdigit():
        raise RuntimeError("Cannot determine the interactive user")
    return sid


def task_name(sid):
    return "Codex Memory Guard " + hashlib.sha256(sid.encode("ascii")).hexdigest()[:12]


def _shortcut():
    return default_codex_dir() / DEFAULT_STATE_DIR_NAME / "desktop-preview.lnk"


def _shell_link(interpreter, script, *, create=False, removing=False):
    """Build or check a user shortcut without running any plugin code elevated."""
    link = _shortcut()
    if not create and not link.is_file():
        return False
    if create:
        link.parent.mkdir(parents=True, exist_ok=True)
    # Use Windows Script Host only for the local shortcut, never in the scheduled task.
    js = """
var a = WScript.Arguments, shell = new ActiveXObject("WScript.Shell");
var link = shell.CreateShortcut(a(0)), args = '-I -B "' + a(2) + '" watch desktop';
if (a(3) === 'create') {
    link.TargetPath = a(1);
    link.Arguments = args;
    link.WindowStyle = 7;
    link.Description = 'Codex Memory Guard desktop preview';
    link.Save();
    link = shell.CreateShortcut(a(0));
}
var target = link.TargetPath.toLowerCase(), sep = String.fromCharCode(92);
var prior = a(3) === 'remove' && link.Description === 'Codex Memory Guard desktop preview'
    && target.charAt(1) === ':' && target.charAt(2) === sep
    && target.slice(target.lastIndexOf(sep) + 1) === 'pythonw.exe';
WScript.Quit((target === a(1).toLowerCase() || prior) && link.Arguments === args ? 0 : 1);
"""
    with tempfile.TemporaryDirectory(prefix="cmg-") as folder:
        helper = Path(folder) / "shortcut.js"
        helper.write_text(js, encoding="ascii")
        check = subprocess.run([SYSTEM / "cscript.exe", "//NoLogo", "//B", helper, link,
                                interpreter, script, "create" if create else ("remove" if removing else "check")],
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
    return check.returncode == 0


def task_xml(sid, interpreter, script, *, direct=False):
    selection = f'<QueryList><Query Id="0" Path="{CHANNEL}"><Select Path="{CHANNEL}">{QUERY}</Select></Query></QueryList>'
    args = subprocess.list2cmdline(["-I", "-B", str(script), "watch", "desktop"])
    # Windows ignores LeastPrivilege for the built-in Administrator. Hand off to
    # the existing Explorer shell so the watcher inherits its ordinary token.
    if sid.endswith("-500") and not direct:
        interpreter = SYSTEM.parent / "explorer.exe"
        args = subprocess.list2cmdline([str(_shortcut())])
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.3" xmlns="{NAMESPACE}">
  <RegistrationInfo><Description>{MARKER}</Description></RegistrationInfo>
  <Triggers><EventTrigger><Enabled>true</Enabled><Subscription>{escape(selection)}</Subscription></EventTrigger></Triggers>
  <Principals><Principal id="User">
    <UserId>{sid}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel>
  </Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
  </Settings>
  <Actions Context="User"><Exec>
    <Command>{escape(str(interpreter))}</Command><Arguments>{escape(args)}</Arguments>
  </Exec></Actions>
</Task>"""


def _read_task_xml(name):
    """Read the same task directly from Task Scheduler if schtasks fails."""
    # Distinguish file-not-found from a failed read before any registration.
    js = """
var service = new ActiveXObject("Schedule.Service");
service.Connect();
var folder = service.GetFolder(String.fromCharCode(92));
try {
    var task = folder.GetTask(WScript.Arguments(0));
    WScript.StdOut.Write(task.Xml);
} catch (e) {
    if ((e.number >>> 0) === 0x80070002) {
        WScript.StdOut.Write("TASK_NOT_FOUND");
        WScript.Quit(0);
    }
    WScript.Quit(3);
}
"""
    with tempfile.TemporaryDirectory(prefix="cmg-") as folder:
        helper = Path(folder) / "read-task.js"
        helper.write_text(js, encoding="ascii")
        query = subprocess.run([SYSTEM / "cscript.exe", "//NoLogo", "//B", "//U", helper, name],
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
    if query.returncode or not query.stdout:
        raise RuntimeError("Could not verify the Windows launch task.")
    text = query.stdout.decode("utf-16-le").lstrip("\ufeff")
    return None if text == "TASK_NOT_FOUND" else text


def _registered(name):
    try:
        query = subprocess.run([SCHEDULER, "/Query", "/TN", name, "/XML"], timeout=10,
                               capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        query = None
    if query is None or query.returncode or not query.stdout:
        text = _read_task_xml(name)
        if text is None:
            return None
    else:
        raw = query.stdout
        text = raw.decode("utf-16" if b"\0" in raw else "mbcs").lstrip("\ufeff")
    task = ET.fromstring(text)
    if task.findtext(".//{*}Description") != MARKER:
        raise RuntimeError("Unrelated scheduled task with the same name")
    return task


def _register_change(args):
    """Elevate only the Windows task registration utility, never the watcher."""
    class ExecuteInfo(c.Structure):
        _fields_ = [
            ("size", w.DWORD), ("mask", w.ULONG), ("hwnd", w.HWND),
            ("verb", w.LPCWSTR), ("file", w.LPCWSTR), ("params", w.LPCWSTR),
            ("directory", w.LPCWSTR), ("show", c.c_int), ("instance", w.HINSTANCE),
            ("idlist", w.LPVOID), ("cls", w.LPCWSTR), ("key", w.HKEY),
            ("hotkey", w.DWORD), ("icon", w.HANDLE), ("process", w.HANDLE),
        ]

    info = ExecuteInfo()
    info.size = c.sizeof(info)
    info.mask = 0x40 | 0x100  # SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC
    info.verb, info.file, info.params = "runas", str(SCHEDULER), subprocess.list2cmdline(args)
    info.directory, info.show = str(SYSTEM), 0
    if not c.WinDLL("shell32", use_last_error=True).ShellExecuteExW(c.byref(info)):
        raise c.WinError(c.get_last_error())
    process = w.HANDLE(info.process)
    try:
        code = w.DWORD()
        if kernel.WaitForSingleObject(process, 30000) != 0 or not kernel.GetExitCodeProcess(process, c.byref(code)):
            raise RuntimeError("Registration did not report completion")
        if code.value:
            raise RuntimeError(f"Task Scheduler returned {code.value}")
    finally:
        kernel.CloseHandle(process)


def _matches(current, expected, *, removing=False):
    # schtasks /Query /XML omits default values such as LeastPrivilege and Enabled.
    command = current.findtext(".//{*}Command") or ""
    required = expected.findtext(".//{*}Command") or ""
    # A Python upgrade can move pythonw.exe. Only removal may accept the
    # old interpreter, with the exact same user, trigger and script arguments.
    prior = (removing and Path(command).is_absolute() and Path(required).is_absolute()
             and Path(command).name.lower() == Path(required).name.lower() == "pythonw.exe")
    keys = ("Description", "Subscription", "Arguments", "UserId", "LogonType", "ExecutionTimeLimit",
            "DisallowStartIfOnBatteries", "StopIfGoingOnBatteries")
    return (
        len(current.findall(".//{*}Actions/*")) == len(current.findall(".//{*}Triggers/*")) == 1
        and current.findtext(".//{*}RunLevel", "LeastPrivilege") == "LeastPrivilege"
        and (command == required or prior)
        and all(e.text == "true" or (removing and e.text == "false")
                for e in current.findall(".//{*}Enabled"))
        and all(current.findtext(".//{*}" + k) == expected.findtext(".//{*}" + k) for k in keys)
    )


def _entrypoint(action):
    home = default_codex_dir()
    root = Path(__file__).resolve().parents[2]
    market = desktop_entry.market_name(root, home)
    if market is None or market == MARKETPLACE_NAME:
        return default_agents_plugins_dir() / "plugins" / PLUGIN_NAME / "scripts/codex_memory_guard.py"
    # Task Scheduler needs a path that survives replacement of the versioned cache.
    path = home / DEFAULT_STATE_DIR_NAME / f"desktop-{market}.py"
    if action == "enable":
        desktop_entry.install_entry(path, home, market, root / "scripts" / "codex_memory_guard.py")
    return path


def configure(action):
    sid = user_sid()
    name = task_name(sid)
    interpreter = Path(sys.executable).with_name("pythonw.exe")
    script = _entrypoint(action)
    current = _registered(name)
    via_shell = sid.endswith("-500")
    migrate = (via_shell and current is not None and
               _matches(current, ET.fromstring(task_xml(sid, interpreter, script, direct=True)),
                        removing=action == "disable"))
    if current is not None and action != "status" and not migrate:
        same = _matches(current, ET.fromstring(task_xml(sid, interpreter, script)),
                        removing=action == "disable")
        if not same or (via_shell and not _shell_link(interpreter, script, removing=action == "disable")):
            raise RuntimeError("A different install owns desktop activation. Disable it from that install first.")
    if action == "enable" and via_shell:
        if c.windll.shell32.IsUserAnAdmin():
            raise RuntimeError("Configure the watcher from an ordinary Windows session.")
        if not _shell_link(interpreter, script, create=not _shortcut().exists()):
            raise RuntimeError("Cannot verify the desktop preview shortcut.")
    if action == "enable" and (current is None or migrate):
        if not script.is_file() or not interpreter.is_file():
            raise RuntimeError("Install the plugin and Python for Windows first")
        with tempfile.TemporaryDirectory(prefix="cmg-") as folder:
            xml = Path(folder) / "activation.xml"
            xml.write_text(task_xml(sid, interpreter, script), encoding="utf-16")
            _register_change(["/Create", "/TN", name, "/XML", str(xml)] + (["/F"] if migrate else []))
        current = _registered(name)
        if current is None:
            raise RuntimeError("Could not read back the installed task")
    elif action == "disable" and current is not None:
        _register_change(["/Delete", "/TN", name, "/F"])
        current = _registered(name)
        if current is not None:
            raise RuntimeError("The scheduled task is still present")
        if via_shell and _shell_link(interpreter, script, removing=True):
            _shortcut().unlink(missing_ok=True)
    if action == "disable" and script.name.startswith("desktop-") and script.is_file():
        if not script.is_symlink() and script.read_bytes().startswith(desktop_entry.MARKER):
            script.unlink()
    valid = False
    if current is not None:
        expected = ET.fromstring(task_xml(sid, interpreter, script))
        valid = _matches(current, expected) and interpreter.is_file() and script.is_file()
        if valid and script.name.startswith("desktop-"):
            valid = script.read_bytes() == Path(desktop_entry.__file__).read_bytes()
        if valid and via_shell:
            valid = _shell_link(interpreter, script)
        if action == "enable" and not valid:
            raise RuntimeError("Existing task differs from this installation. Inspect it before replacing it.")
    return {"registered": current is not None, "enabled": valid, "event_id": 201, "auto_reap": False}
