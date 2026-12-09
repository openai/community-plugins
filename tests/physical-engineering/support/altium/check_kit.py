"""Rebuild both import pairs from the extracted kit and compare the six pins to KiCad."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

KIT = Path(__file__).resolve().parent
PLUGIN = KIT / "plugins/physical-engineering"
EXAMPLE = PLUGIN / "references/altium-indicator"


def run(script, *args):
    proc = subprocess.run([sys.executable, "-IS", PLUGIN / "scripts" / script, *args],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    if proc.returncode:
        raise ValueError(proc.stderr or proc.stdout)
    return json.loads(proc.stdout)


def check():
    with tempfile.TemporaryDirectory() as tmp:
        for mode in ("placed", "routed"):
            path = Path(tmp) / mode
            args = ["--layout", EXAMPLE / "layout.json"] if mode == "routed" else []
            manifest = run("altium_design.py", "build", EXAMPLE / "parts.json", EXAMPLE / "wire.json", path, *args)
            for name in [*manifest["sha256"], "manifest.json"]:
                if (path / name).read_bytes() != (KIT / "import" / mode / name).read_bytes():
                    raise ValueError(f"Rebuilt {mode}/{name} differs from the kit")
            found = run("altium.py", "compare-nets", KIT / "control/expected.csv", path / "expected.csv",
                        "--rename", "/VCC=VCC", "--rename", "/LED_A=LED_A", "--rename", "/RETURN=RETURN")
            if found["status"] != "match" or found["expected"]["pins"] != 6:
                raise ValueError("Check the indicator control")
            print(f"{mode} matches the supplied files and all six KiCad reference pins.")
    print("Offline preparation passed. Designer import, editing and rule checks still need Windows.")


if __name__ == "__main__":
    try:
        check()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
