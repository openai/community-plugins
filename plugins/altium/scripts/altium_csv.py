"""Convert supplied Altium report tables into portable BOM and placement rows."""
import csv
from decimal import Decimal, localcontext
from pathlib import Path
import re
from urllib.parse import urlsplit

PART = ("Value", "Comment", "Footprint", "Manufacturer", "MPN", "Supplier", "OrderCode",
        "Role", "Pack", "MOQ", "Source")
ALIASES = {
    "Reference": ("designator", "designators", "references", "refdes", "ref"),
    "Quantity": ("qty",),
    "Footprint": ("package",),
    "Manufacturer": ("manufacturer1", "manufacturername", "mfr"),
    "MPN": ("manufacturerpartnumber", "manufacturerpartnumber1", "manufacturerpart#",
            "mfrpartnumber", "mfrpart#"),
    "Supplier": ("supplier1",),
    "OrderCode": ("supplierpartnumber", "supplierpartnumber1", "lcscpart#"),
    "Fitted": ("populated", "populate"),
    "DNP": ("dni", "donotpopulate", "donotinstall", "donotfit", "notfitted"),
    "Manual": ("manualreason", "manualfitreason"),
    "Side": ("layer", "tb", "t/b"),
    "Rotation": ("rot", "rotation(deg)", "rotation(°)", "rotation(degrees)"),
}
NAMES = {s: name for name in (*PART, *ALIASES)
         for s in (name.lower(), *ALIASES.get(name, ()))}
NUMBER = r"([+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))"
AXIS = re.compile(r"(mid|center)([xy])(?:\((mm|mils?)\)|\[(mm|mils?)\]|(mm|mils?))?$")
SIDES = {"top": "top", "toplayer": "top", "t": "top",
         "bottom": "bottom", "bottomlayer": "bottom", "b": "bottom"}
EXCLUDED = {"not fitted", "dnp", "dni", "do not populate", "do not fit", "do not install"}


def text(value, label):
    if (not isinstance(value, str) or not value.strip()
            or any(ord(c) < 32 for c in value) or value.lstrip().startswith(("=", "+", "-", "@"))):
        raise ValueError(f"Expected nonempty, single-line spreadsheet-safe text for {label}")
    return value.strip()


def count(value, label):
    if not re.fullmatch(r"[1-9][0-9]{0,14}", str(value)):
        raise ValueError(f"Expected a positive integer of at most 15 digits for {label}")
    return int(value)


def key(value):
    return re.sub(r"[ _-]+", "", value.casefold())


def table(path, placement, variant=None):
    """Allow the standard pick-and-place preamble, never skip unknown data rows."""
    def check_variant(value):
        if value and variant is not None and value != variant:
            report = "Placement" if placement else "BOM"
            raise ValueError(f"{report} variant {value!r} differs from {variant!r}")

    units = None
    seen = set()
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header, rows = [], []
            for cells in reader:
                if not any(cell.strip() for cell in cells):
                    continue
                if not header:
                    # Versions can put a report label and value in one cell or two.
                    label, sep, value = cells[0].partition(":")
                    field = label.strip().casefold()
                    if field == "units used":
                        field = "units"
                    if (placement and not seen and field == "altium designer pick and place locations"
                            and not any(cells[1:])):
                        seen.add("title")
                        continue
                    # Designer may print the output path verbatim, even with commas.
                    # Treat it as a label only. Never open paths supplied by a report.
                    if (seen == {"title"} and re.fullmatch(
                            r"(?:[A-Za-z]:[\\/]|\\\\).+\.csv", ",".join(cells).strip(), re.I)):
                        seen.add("output path")
                        continue
                    if "title" in seen and len(cells) == 1:
                        if re.fullmatch(r"={3,}", cells[0].strip()):
                            continue
                        if cells[0].strip().casefold() == "file design information:":
                            seen.add("information")
                            continue
                    if placement and (sep or len(cells) >= 2) and not any(cells[2:]) and field in {
                            "filename", "date", "time", "revision", "variant", "units"}:
                        other = cells[1].strip() if len(cells) > 1 else ""
                        if field in seen or (value.strip() and other):
                            raise ValueError(f"Ambiguous placement {field.title()} declaration")
                        seen.add(field)
                        value = value.strip() or other
                        if field == "units":
                            units = unit(value)
                        if field == "variant":
                            check_variant(value)
                        continue
                    header = [cell.strip() for cell in cells]
                    continue
                if len(cells) != len(header):
                    raise ValueError(f"Wrong number of fields in {path.name}, line {reader.line_num}")
                rows.append(cells)
    except (csv.Error, UnicodeError, OSError) as exc:
        raise ValueError(f"Cannot read {path.name}: {exc}") from exc

    names, axes = [], {}
    for heading in header:
        # Consolidated BomDoc quantities are per variant, not per fitted row.
        if not placement and re.search(r"^qty\s*@|\s-\s+qty$", heading, re.I):
            raise ValueError("Export a BOM for a single variant, not consolidated quantities")
        name = key(heading)
        if re.fullmatch(r"(?:manufacturer|supplier)(?:partnumber)?[0-9]+", name) and name not in NAMES:
            raise ValueError(f"Export one selected part and supplier in slot 1, found {heading!r}")
        axis = AXIS.fullmatch(name) if placement else None
        if axis:
            name = axis[2].upper()
            suffix = next((s for s in axis.groups()[2:] if s), None)
            axes[name] = (axis[1], heading, unit(suffix) if suffix else None)
        else:
            name = NAMES.get(name, name)
        if not name or name in names:
            raise ValueError(f"Empty or ambiguous column {heading!r} in {path.name}")
        names.append(name)
    if "Reference" not in names or not rows:
        raise ValueError(f"Need a Designator column and data rows in {path.name}")
    if placement and (set(axes) != {"X", "Y"} or axes["X"][0] != axes["Y"][0]
                      or not {"Side", "Rotation"} <= set(names)):
        raise ValueError("Need matching Center X/Y or Mid X/Y, Layer and Rotation")
    if "variant" in names:
        column = names.index("variant")
        for cells in rows:
            check_variant(cells[column].strip())
    return [dict(zip(names, cells)) for cells in rows], axes, units


def unit(value):
    name = value.strip().lower()
    if name not in ("mm", "mil", "mils"):
        raise ValueError(f"Expected mm or mil units, got {value!r}")
    return "mm" if name == "mm" else "mil"


def fitted(row):
    flags = set()
    for column in ("Fitted", "DNP"):
        if column not in row:
            continue
        value = row[column].strip().casefold()
        if column == "DNP" and not value:
            continue
        if value in ("1", "yes", "true", "y"):
            flags.add(column == "Fitted")
        elif value in ("0", "no", "false", "n"):
            flags.add(column != "Fitted")
        elif value in EXCLUDED:
            flags.add(False)
        elif value == "fitted":
            flags.add(True)
        else:
            raise ValueError(f"Unknown {column} state for {row['Reference']!r}")
    if len(flags) > 1:
        raise ValueError(f"Conflicting fitted and DNP states for {row['Reference']!r}")
    if False not in flags and any(row.get(k, "").strip().casefold() in EXCLUDED for k in ("Value", "Comment")):
        raise ValueError(f"Explicitly mark DNP in the fitted state for {row['Reference']!r}")
    return False not in flags


def references(rows, placement=False):
    seen = set()
    for row in rows:
        refs = re.split(r"\s*[,;]\s*|\s+", row["Reference"].strip())
        if placement and len(refs) != 1:
            raise ValueError("Each placement needs one designator")
        fit = fitted(row)
        if "Quantity" in row:
            qty = row["Quantity"].strip()
            if not (not fit and qty == "0") and count(qty, "Quantity") != len(refs):
                raise ValueError(f"Quantity disagrees with designators {refs}")
        for ref in refs:
            if (not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:/+#-]*", ref)
                    or re.fullmatch(r"[A-Za-z]+\d+(?:-|\.\.|:)[A-Za-z]*\d+", ref)
                    or ref.casefold() in seen):
                raise ValueError(f"Invalid, compressed or duplicate designator {ref!r}")
            seen.add(ref.casefold())
            yield ref, row, fit


def add_part(part, row, ref):
    for field in PART:
        if row.get(field, "").strip():
            value = text(row[field], f"{ref} {field}")
            if field in ("Pack", "MOQ"):
                count(value, field)
            if field == "Source":
                url = urlsplit(value)
                if url.scheme != "https" or not url.hostname or url.username is not None:
                    raise ValueError(f"Expected an HTTPS Source for {ref}")
            if part.setdefault(field, value) != value:
                raise ValueError(f"Conflicting {field} for {ref}")


def position(row, ref, axes, declared):
    side = SIDES.get(re.sub(r" +", "", row["Side"].strip().lower()))
    if not side:
        raise ValueError(f"Expected top or bottom layer for {ref}")
    angle = re.fullmatch(NUMBER + r"\s*(?:°|deg|degrees)?", row["Rotation"].strip(), re.I)
    if not angle:
        raise ValueError(f"Expected rotation in degrees for {ref}")
    pose = {"Side": side, "Rotation": format(Decimal(angle[1]), "f")}
    used = set()
    for axis in ("X", "Y"):
        match = re.fullmatch(NUMBER + r"\s*(mm|mils?)?", row[axis].strip(), re.I)
        if not match:
            raise ValueError(f"Invalid placement {axis} for {ref}")
        labels = declared | {axes[axis][2], unit(match[2]) if match[2] else None}
        labels.discard(None)
        if len(labels) != 1:
            raise ValueError(f"Missing or conflicting units for {ref} {axis}. Declare mm or mil.")
        scale = labels.pop()
        used.add(scale)
        value = Decimal(match[1])
        if scale == "mil":
            with localcontext() as context:
                context.prec = len(match[1]) + 4
                value *= Decimal("0.0254")
        raw = format(value, "f")
        pose[axis] = raw.rstrip("0").rstrip(".") if "." in raw else raw
    return pose, used


def write(path, columns, records):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("Reference", *columns), lineterminator="\n")
        writer.writeheader()
        for ref, row in sorted(records.items()):
            writer.writerow({"Reference": ref, **row})


def normalize(bom: Path, placements: Path, dest: Path, *, units: str | None = None,
              variant: str | None = None) -> dict:
    """Write one row per fitted reference and per machine placement. No native checks."""
    if units not in (None, "mm", "mil"):
        raise ValueError("units must be mm or mil")
    bom_rows, _, _ = table(bom, False, variant)
    place_rows, axes, preamble = table(placements, True, variant)
    parts, excluded, manual, poses = {}, [], {}, {}
    for ref, row, fit in references(bom_rows):
        reason = row.get("Manual", "")
        if reason.strip():
            if not fit:
                raise ValueError(f"Manual fit conflicts with DNP for {ref}")
            if reason.strip().casefold() in ("0", "1", "yes", "no", "y", "n", "true", "false"):
                raise ValueError(f"Give a manual fit reason for {ref} or leave the field empty")
            manual[ref] = text(reason, f"{ref} manual fit reason")
        if fit:
            parts[ref] = {"Quantity": "1"}
            add_part(parts[ref], row, ref)
        else:
            excluded.append(ref)

    used = set()
    for ref, row, fit in references(place_rows, placement=True):
        if not fit or ref not in parts or ref in manual or row.get("Manual", "").strip():
            raise ValueError(f"Placement {ref} must match a fitted, non-manual BOM designator")
        add_part(parts[ref], row, ref)
        declared = {units, preamble, unit(row["units"]) if "units" in row else None}
        poses[ref], labels = position(row, ref, axes, declared)
        used.update(labels)
    missing = parts.keys() - poses.keys() - manual.keys()
    if missing:
        raise ValueError(f"Missing placements or explicit manual fit reasons for {sorted(missing)}")
    if len(used) != 1:
        raise ValueError("Mixed placement units. Export all coordinates in mm or all in mil.")
    outputs = (dest / "bom.csv", dest / "placements.csv")
    if not dest.is_dir() or any(path.exists() or path.is_symlink() for path in outputs):
        raise ValueError("Use a directory without an existing bom.csv or placements.csv")
    write(dest / "bom.csv", ("Quantity", *PART), parts)
    write(dest / "placements.csv", ("X", "Y", "Side", "Rotation"), poses)
    return {"fitted": len(parts), "placed": len(poses), "excluded_dnp": sorted(excluded),
            "manual": dict(sorted(manual.items())), "units": used.pop(),
            "coordinate_columns": [axes[axis][1] for axis in ("X", "Y")]}
