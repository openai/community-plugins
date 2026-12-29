"""Check a Designer snapshot against independent pin exports and package reviewed outputs."""
import argparse
import csv
from hashlib import md5, sha256
from html.parser import HTMLParser
import json
from pathlib import Path, PureWindowsPath
import re
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.dont_write_bytecode = True
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from altium_nets import compare, inventory as pins
from altium_snapshot import copy_file, file_hash, inventory, regular, verify


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Report(HTMLParser):
    """Read Designer's English Output Job tables without following embedded paths."""
    def __init__(self, path):
        super().__init__()
        self.rows, self.titles = [], []
        self.row = self.field = None
        body = path.read_text(encoding="utf-8-sig")
        require(re.search(r"</body>\s*</html>\s*\Z", body, re.I), f"Incomplete HTML report: {path.name}")
        self.feed(body)
        self.close()
        require(self.row is None and self.field is None, "Incomplete report row")

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            require(self.row is None, "Nested report rows")
            self.row = []
        if tag == "h1" or tag in ("td", "th") and self.row is not None:
            require(self.field is None, "Nested report fields")
            self.field = tag
            self.value = []

    def handle_data(self, data):
        if self.field:
            self.value.append(data)

    def handle_endtag(self, tag):
        if tag == "tr":
            require(self.row and self.field is None, "Empty or malformed report row")
            self.rows.append(self.row)
            self.row = None
        if tag in ("td", "th", "h1") and self.field:
            require(tag == self.field, "Mismatched report field")
            value = " ".join("".join(self.value).split())
            if value:
                (self.titles if tag == "h1" else self.row).append(value)
            self.field = None

    def pop(self, key):
        require(self.rows and len(self.rows[0]) == 2 and self.rows[0][0] == key,
                f"Expected report field {key}")
        return self.rows.pop(0)[1]


def reports(root, record):
    results = {}
    board, = [Path(p).name for p in record["sha256"] if p.startswith("project/") and p.lower().endswith(".pcbdoc")]
    for kind in ("erc", "drc"):
        names = [p for p in record["sha256"] if p.startswith(f"reports/{kind}/")]
        require(len(names) == 1, f"Capture one {kind.upper()} HTML report")
        path = root / names[0]
        report = Report(path)
        date, time = report.pop("Date:"), report.pop("Time:")
        if kind == "drc":
            report.pop("Elapsed Time:")
        source = PureWindowsPath(report.pop("Filename:")).name
        results[kind] = {"file": names[0], "date": date, "time": time, "source": source}
        if kind == "erc":
            require(report.titles == ["Electrical Rule Check Report"] and
                    source.casefold() in (path.name.casefold(), record["project"].casefold()) and
                    report.rows == [["Class", "Document", "Message"], ["Successful Compile; No Violations Found."]],
                    "Expected the original successful Electrical Rule Check report with no findings")
        else:
            require(report.titles == ["Design Rule Verification Report"] and source.casefold() == board.casefold(),
                    "Expected Design Rule Verification report for this PCB")
            for field in ("Warnings:", "Rule Violations:"):
                require(report.pop(field) == "0", f"DRC has nonzero or unknown {field}")
            if report.rows and report.rows[0][0] == "Waived Violations:":
                require(report.pop("Waived Violations:") == "0", "DRC has waived violations")
            require(report.rows[:3] == [["Warnings", "Count"], ["Total", "0"], ["Rule Violations", "Count"]]
                    and report.rows[-1:] == [["Total", "0"]], "Missing clean DRC totals or extra findings")
            rules = report.rows[3:-1]
            require(all(len(row) == 2 and row[1] == "0" and row[0] != "Total" for row in rules),
                    "Expected zero findings on each DRC rule")
            require(not any(row[0].startswith("Short-Circuit Constraint") and
                            "(Allowed=No)" not in row[0].replace(" ", "") for row in rules),
                    "Short-circuit rule permits shorts or has an unknown setting")
            for rule in ("Clearance Constraint", "Short-Circuit Constraint", "Un-Routed Net Constraint"):
                require(any(row[0].startswith(rule + " ") and row[0].replace(" ", "").endswith(
                    "((All))" if rule.startswith("Un-") else "(All),(All)") for row in rules),
                    f"Missing all-board {rule} check")
            results[kind]["rules"] = len(rules)
    return results


def attr(data, key):
    found = re.findall(r"^%TF\." + key + r",([^*\r\n]+)\*%$", data, re.M)
    require(len(found) == 1, f"Expected one Gerber X2 {key} attribute")
    return found[0]


def check_gerber(data, layers):
    require(data.endswith("M02*") and data.count("M02*") == 1, "Invalid Gerber terminator")
    if "%TF.MD5" in data:
        prefix, _, tail = data.partition("%TF.MD5,")
        digest = md5(prefix.replace("\n", "").encode(), usedforsecurity=False).hexdigest()
        require(tail.lower() == digest + "*%\nm02*", "Gerber X2 checksum mismatch")
    units = re.findall(r"^%MO(MM|IN)\*%$", data, re.M)
    require(len(units) == 1 and re.search(r"^%FSLAX\d\dY\d\d\*%$", data, re.M),
            "Missing Gerber coordinate format or units")
    frame = (attr(data, "SameCoordinates"), units[0], attr(data, "Part"))
    require(frame[2] == "Single", "Export a single PCB, without panelization")
    fields = attr(data, "FileFunction").split(",")
    kind = fields[0]
    if kind == "Copper":
        require(len(fields) in (3, 4) and re.fullmatch(r"L[1-9]\d?", fields[1]), "Invalid copper layer")
        index = int(fields[1][1:])
        require(index <= layers and fields[2] == ("Top" if index == 1 else "Bot" if index == layers else "Inr"),
                "Gerber copper layer differs from declared stack")
        role = fields[1]
    elif kind in ("Soldermask", "Paste", "Legend"):
        require(len(fields) == 2 and fields[1] in ("Top", "Bot"), f"Unknown {kind} layer")
        role = ",".join(fields)
    elif kind == "Profile":
        require(fields[1:] in (["NP"], ["P"]), "Expected a board profile")
        role = kind
    else:
        require(kind in ("Plated", "NonPlated") and fields[1:] ==
                ["1", str(layers), "PTH" if kind == "Plated" else "NPTH", "Drill"],
                "Expected Gerber X2 board layers and through drills only")
        role = kind
    if kind in ("Copper", "Profile", "Plated", "NonPlated"):
        require(re.search(r"^(?:G0?[123])?[XY][^*\n]*(?:D0?[13]\*|D0?2\*\nD0?3\*)$", data, re.M),
                f"Empty {role} plot")
    return role, frame


def nc_drill(data):
    header, sep, body = data.partition("\n%\n")
    units = re.findall(r"^(METRIC|INCH)(?:,[LT]Z)?$", header, re.M)
    require(header.startswith("M48\n") and sep and body.endswith("\nM30") and len(units) == 1,
            "Expected Altium Excellon drill output")
    tools = set()
    for line in header.splitlines():
        if line.startswith("T"):
            tool = re.fullmatch(r"T(\d+)(?:F\d+)?(?:S\d+)?C(\d+(?:\.\d+)?)", line)
            require(tool and int(tool[1]) > 0 and int(tool[1]) not in tools and float(tool[2]) > 0,
                    "Invalid or duplicate NC drill definition")
            tools.add(int(tool[1]))

    # A later tool selection cannot authorize an earlier hole. T00 unloads the tool.
    active = 0
    have_position = False
    unit_code = "M71" if units[0] == "METRIC" else "M72"
    axis = r"[+-]?[0-9]+(?:\.[0-9]+)?"
    for raw in body.splitlines()[:-1]:  # final M30 checked above
        line = raw.partition(";")[0].strip()
        if not line or line in ("G90", "G05", unit_code):
            continue
        if re.fullmatch(r"T[0-9]+", line):
            active = int(line[1:])
            require(active == 0 or active in tools, "Selected undefined NC drill tool")
            continue
        hit = re.fullmatch(rf"(X{axis})?(Y{axis})?", line)
        require(hit, "Unsupported or malformed NC drill command")
        require(active, "Missing active NC drill tool at coordinate")
        require(have_position or (hit[1] and hit[2]), "First NC drill hit needs both X and Y")
        have_position = True
    require(have_position, "Missing NC drill coordinates")


def fabrication(root, record, layers):
    require(2 <= layers <= 64, "Declare the actual number of copper layers (2–64)")
    roles, frames = {}, set()
    for name in sorted(record["sha256"]):
        if not name.startswith("fabrication/"):
            continue
        path = root / name
        require(path.parent == root / "fabrication" and re.fullmatch(r"[a-zA-Z0-9_ .()+-]+", path.name),
                "Use a flat fabrication folder with portable filenames")
        data = path.read_text(encoding="utf-8-sig").strip()
        if path.suffix.lower() in (".txt", ".drl", ".xln"):
            nc_drill(data)
            role = "NC:" + path.name
        else:
            require(re.fullmatch(r"\.g[a-z0-9]+", path.suffix.lower()), "Unexpected fabrication file")
            role, frame = check_gerber(data, layers)
            frames.add(frame)
        require(role not in roles, f"Duplicate fabrication layer {role}")
        roles[role] = name
    wanted = {f"L{i}" for i in range(1, layers + 1)} | {"Profile"}
    wanted.update(f"{layer},{side}" for layer in ("Soldermask", "Paste", "Legend") for side in ("Top", "Bot"))
    require(not wanted - roles.keys(), f"Missing Gerber layers: {sorted(wanted - roles.keys())}")
    require(len(frames) == 1, "Inconsistent Gerber coordinate identifiers or units")
    has_nc = any(role.startswith("NC:") for role in roles)
    require(has_nc != bool({"Plated", "NonPlated"} & roles.keys()), "Supply either X2 drills or NC drill files")
    return roles


def check(args):
    root = args.manifest.parent
    record = verify(args.manifest, args.project, args.expect_sha256)
    for path in (args.expected, args.schematic, args.pcb):
        regular(path)
    require(not args.expected.samefile(args.pcb), "Expected and PCB pins must come from separate files")
    checks = reports(root, record)
    for key, left, right, renames in (
        ("schematic", args.expected, args.schematic, args.rename),
        ("pcb", args.schematic, args.pcb, []),
    ):
        result = compare(left, right, renames)
        require(result["status"] == "match", f"{key} pin mismatch: {json.dumps(result)}")
        checks[key] = result
    with (root / "bom.csv").open(encoding="utf-8", newline="") as stream:
        refs = {row["Reference"] for row in csv.DictReader(stream)} | set(record["components"]["excluded_dnp"])
    nets, info = pins(args.pcb)
    require(checks["schematic"]["observed"] == checks["pcb"]["expected"]
            and checks["pcb"]["observed"] == info, "Pin inventory changed during verification")
    unknown = {ref for net in nets.values() for ref, _ in net} - refs
    require(not unknown, f"PCB references absent from the BOM: {sorted(unknown)}")
    if "board.step" in record["sha256"]:
        step = (root / "board.step").read_bytes().strip()
        require(step.startswith(b"ISO-10303-21;") and step.endswith(b"END-ISO-10303-21;")
                and b"DATA;" in step and b"ENDSEC;" in step, "Incomplete STEP")
    if args.layers is not None:
        checks["fabrication"] = fabrication(root, record, args.layers)
    return record, checks


def export(args, record, checks):
    dest = args.output.absolute()
    require(not dest.exists() and not dest.is_symlink(), "Choose a new output directory")
    for folder in (args.manifest.parent, args.project.parent):
        require(not dest.resolve().is_relative_to(folder.resolve()), "Keep outputs outside the project and snapshot")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "package"
        for name in ("bom.csv", "placements.csv", "board.step"):
            if name in record["sha256"]:
                copy_file(args.manifest.parent / name, stage / name)
                require(file_hash(stage / name) == record["sha256"][name], f"Changed output: {name}")
        with ZipFile(stage / "fabrication.zip", "x") as archive:
            for name in sorted(checks["fabrication"].values()):
                src = args.manifest.parent / name
                data = regular(src).read_bytes()
                info = ZipInfo(src.name)
                info.create_system, info.external_attr = 3, 0o100644 << 16
                archive.writestr(info, data, compress_type=ZIP_DEFLATED)
        verify(args.manifest, args.project, args.expect_sha256)
        for path, info in ((args.expected, checks["schematic"]["expected"]),
                           (args.schematic, checks["schematic"]["observed"]), (args.pcb, checks["pcb"]["observed"])):
            require(file_hash(regular(path)) == info["sha256"], "Pin inventory changed during export")
        with ZipFile(stage / "fabrication.zip") as archive:
            for name in checks["fabrication"].values():
                require(sha256(archive.read(Path(name).name)).hexdigest() == record["sha256"][name],
                        f"Changed fabrication file: {name}")
        receipt = {key: record[key] for key in ("revision", "variant", "origin", "designer_version", "components")}
        receipt.update(checks=checks, snapshot_sha256=args.expect_sha256, sha256=inventory(stage),
                       provenance="Supplied exports checked offline. Designer execution and file origins unverified.")
        (stage / "manifest.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                                             encoding="utf-8", newline="\n")
        require(not dest.exists() and not dest.is_symlink(), "Output directory appeared during export")
        stage.rename(dest)
    return file_hash(dest / "manifest.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("verify", "export"):
        cmd = sub.add_parser(action)
        cmd.add_argument("manifest", type=Path, help="Original altium.py capture manifest.json")
        if action == "export":
            cmd.add_argument("output", type=Path, help="Fresh destination outside the snapshot and project")
        for name in ("project", "expected", "schematic", "pcb"):
            cmd.add_argument("--" + name, type=Path, required=True)
        cmd.add_argument("--expect-sha256", required=True, help="Previously reviewed snapshot digest")
        cmd.add_argument("--rename", action="append", default=[], metavar="EXPECTED=SCHEMATIC")
        cmd.add_argument("--layers", type=int, required=action == "export",
                         help="Check Gerber X2 and drills for this many copper layers")
    args = parser.parse_args()
    try:
        record, checks = check(args)
        result = {"checks": checks, "snapshot_sha256": args.expect_sha256, "native_checks": "not run"}
        if args.action == "export":
            result["manifest_sha256"] = export(args, record, checks)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, csv.Error) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
