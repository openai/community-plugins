"""Check a supplied Altium snapshot against the digest retained by its reviewer."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys


def check(manifest, expected):
    """Read only local data. Do not import the producer or run anything from the board."""
    root = manifest.parent
    if (manifest.name != "manifest.json" or root.is_symlink() or root.is_junction()
            or manifest.is_symlink() or not manifest.is_file()):
        raise ValueError("Select a local Altium snapshot manifest.json")
    raw = manifest.read_bytes()
    digest = sha256(raw).hexdigest()
    if not isinstance(expected, str) or digest != expected.lower():
        raise ValueError("Snapshot differs from the expected manifest SHA-256")
    record = json.loads(raw)
    if (not isinstance(record, dict) or record.get("schema") != 1 or record.get("provider") != "altium"
            or not isinstance(record.get("sha256"), dict) or not isinstance(record.get("components"), dict)
            or not isinstance(record["components"].get("manual"), dict)
            or not all(isinstance(record.get(key), str) and record[key].strip()
                       for key in ("project", "variant", "origin", "revision", "designer_version"))):
        raise ValueError("Expected an Altium capture manifest for one saved variant")

    # Walk the directory, never paths from an untrusted manifest. Include the
    # whole capture in the downstream request, including optional reports.
    files = {}
    def visit(folder):
        for path in folder.iterdir():
            if path.is_symlink() or path.is_junction():
                raise ValueError(f"Linked file or directory in Altium snapshot: {path.name}")
            if path.is_dir():
                visit(path)
            elif not path.is_file():
                raise ValueError("Expected a regular file in the Altium snapshot")
            elif path.name != ".DS_Store":
                with path.open("rb") as stream:
                    files[path.relative_to(root).as_posix()] = file_digest(stream, "sha256").hexdigest()

    visit(root)
    if (files.get("manifest.json") != digest or "manifest.sha256" not in files
            or (root / "manifest.sha256").read_text(encoding="ascii").strip() != digest):
        raise ValueError("Altium manifest changed since capture")
    payload = {k: v for k, v in files.items() if k not in ("manifest.json", "manifest.sha256")}
    required = {"bom.csv", "placements.csv", "original/bom.csv", "original/placements.csv",
                "project/" + record["project"]}
    if not required <= payload.keys() or payload != record["sha256"]:
        raise ValueError("Altium snapshot files changed or incomplete. Request a fresh capture.")
    return record, files


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--expect-sha256", required=True, help="Digest retained separately at review")
    args = cli.parse_args()
    try:
        record, files = check(args.manifest, args.expect_sha256)
        print(json.dumps({"status": "snapshot hashes match", "native_checks": "not run",
                          "revision": record["revision"], "variant": record["variant"],
                          "origin": record["origin"], "step_sha256": files.get("board.step")}, indent=2))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
