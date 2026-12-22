"""Fixed NXOpen batch journal. One private job directory, one operation, one process.

Run only via the companion launcher. Import NXOpen inside main so the policy,
measurement and transaction logic can be tested without a Siemens installation.
"""
import ctypes
import hashlib
import json
import math
import os
import re
import stat
import sys
import time
from pathlib import Path

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
LITERAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
REQUEST_KEYS = {"schema", "request_id", "operation"}
EDIT_KEYS = {"expression", "expected_mm", "value_mm", "expires_ms"}
MAX_PLAN_MS = 10 * 60 * 1000
OPERATIONS = ("inspect", "edit", "export", "fixture")


class Refused(Exception):
    """Only these fixed codes cross the journal boundary."""


def require(condition, code):
    if not condition:
        raise Refused(code)


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate_key")
    return obj


def plain(path, directory=False):
    info = path.lstat()
    require(not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
            "unsafe_path")
    if directory:
        require(stat.S_ISDIR(info.st_mode), "unsafe_directory")
    else:
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "unsafe_file")
    return info


def digest(path):
    require(0 < plain(path).st_size <= 256 * 1024 * 1024, "invalid_part_size")
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def validate(request):
    require(type(request) is dict and type(request.get("schema")) is int
            and request["schema"] == 1, "bad_schema")
    require(type(request.get("request_id")) is str
            and re.fullmatch(r"[0-9a-f]{32}", request["request_id"]), "bad_request_id")
    op = request.get("operation")
    require(op in OPERATIONS, "bad_operation")
    require(set(request) == (REQUEST_KEYS | EDIT_KEYS if op == "edit" else REQUEST_KEYS),
            "unexpected_fields")
    if op == "edit":
        require(type(request["expires_ms"]) is int, "invalid_deadline")
        name, old, new = (request[k] for k in ("expression", "expected_mm", "value_mm"))
        require(type(name) is str and NAME.fullmatch(name), "invalid_name")
        require(all(type(x) in (int, float) and -10000 <= x <= 10000 for x in (old, new))
                and 1e-6 < abs(new - old) <= 100, "invalid_value")


def check_deadline(request):
    # The launcher owns the absolute deadline. Opening a part or displaying a
    # modal prompt must never reset the original plan's remaining lifetime.
    remaining = request["expires_ms"] - time.time_ns() // 1_000_000
    require(remaining > 0, "plan_expired")
    require(remaining <= MAX_PLAN_MS, "invalid_deadline")


def confirm(request, part_digest):
    expiry = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(request["expires_ms"] / 1000))
    message = (
        "Authorize one Siemens NX edit on an isolated copy?\n\n"
        f"Expression: {request['expression']}\n"
        f"Current: {request['expected_mm']} mm\nNew: {request['value_mm']} mm\n"
        f"Operation: edit / {request['request_id']}\n"
        f"Plan expires: {expiry}\n"
        f"Staged part SHA-256:\n{part_digest}\n\n"
        "Review the values and part fingerprint. Select No to cancel."
    )
    try:
        # MB_YESNO, MB_ICONWARNING, MB_DEFBUTTON2 (No), MB_SETFOREGROUND.
        answer = ctypes.windll.user32.MessageBoxW(None, message, "Confirm Siemens NX edit",
                                                  0x04 | 0x30 | 0x100 | 0x10000)
    except (AttributeError, OSError) as exc:
        raise Refused("confirmation_unavailable") from exc
    require(answer == 6, "confirmation_declined")  # IDYES


def session_version(session):
    # A process-supplied environment variable alone cannot establish the running build.
    raw = session.FullReleaseNumber
    match = re.fullmatch(r"(?:NX\s*|v)?(2512(?:\.[0-9]+)*)", str(raw).strip(), re.IGNORECASE)
    require(match, "unsupported_nx_release")
    return match.group(1)


def cold_start(nx, session):
    require(session.IsBatch and session.Parts.Work is None and session.Parts.Display is None
            and not list(session.Parts), "nonempty_or_interactive_session")
    require(nx.UF.Uf().IsUgmanagerActive() is False, "managed_session")
    version = session_version(session)
    opts = session.Parts.LoadOptions
    no_components = nx.LoadOptions.LoadComponents.NotSet
    opts.ComponentsToLoad = no_components
    opts.UsePartialLoading = False
    opts.SetInterpartData(False, opts.GetInterpartData()[1])
    require(opts.ComponentsToLoad == no_components and not opts.UsePartialLoading
            and opts.GetInterpartData()[0] is False, "unsafe_load_options")
    return version


def open_part(session, path):
    part, load = session.Parts.OpenBaseDisplay(str(path))
    try:
        require(part is not None and load.NumberUnloadedParts == 0, "incomplete_open")
    finally:
        load.Dispose()
    return session.Parts.Work


def check_part(nx, session, part, path):
    require(part is not None and session.Parts.Work.Tag == part.Tag == session.Parts.Display.Tag
            and len(list(session.Parts)) == 1 and Path(part.FullPath) == path, "unexpected_part")
    require(part.IsFullyLoaded and part.PartUnits == nx.BasePart.Units.Millimeters,
            "requires_loaded_mm_part")
    require(part.ComponentAssembly.RootComponent is None, "assembly_not_supported")
    require(not part.Expressions.GetInterpartReferences(), "interpart_reference")
    count = 0
    for feature in part.Features:
        count += 1
        require(count <= 10000, "too_many_features")
        kind = feature.FeatureType.upper()
        require(not any(word in kind for word in ("WAVE", "LINK", "EXTRACT", "INTERPART")),
                "linked_feature")
        require(all(parent.OwningPart.Tag == part.Tag for parent in feature.GetParents()),
                "external_parent")
        require(not feature.GetFeatureErrorMessages(), "feature_errors")
        require(not feature.GetFeatureWarningMessages(), "feature_warnings")
    return count


def lengths(part):
    unit = part.UnitCollection.GetBase("Length")
    records, objects = {}, {}
    for index, expr in enumerate(part.Expressions):
        require(index < 10000, "too_many_expressions")
        require(not expr.IsInterpartExpression, "interpart_expression")
        if expr.Type.lower() != "number" or expr.Units is None or expr.Units.Tag != unit.Tag:
            continue
        name = expr.Name
        require(len(name) <= 256 and name not in objects, "ambiguous_expression")
        value = float(expr.Value)
        require(math.isfinite(value), "invalid_length")
        rhs = expr.RightHandSide.strip()
        dependents = expr.GetReferencingExpressions()
        users = expr.GetUsingFeatures()
        require(all(x.OwningPart.Tag == part.Tag for x in (*dependents, *users)),
                "external_dependency")
        editable = bool(
            (users or dependents) and NAME.fullmatch(name) and not re.fullmatch(r"p[0-9]+", name, re.IGNORECASE)
            and LITERAL.fullmatch(rhs) and float(rhs) == value
            and not (expr.IsNoEdit or expr.IsNoUpdate or expr.IsMeasurementExpression
                     or expr.IsGeometricExpression or expr.IsRightHandSideLockedFromEdit
                     or expr.IsUserLocked or expr.IsMassManagementExp)
        )
        records[name] = {"name": name, "value_mm": value, "editable": editable,
                         "referenced_by": sorted(item.Name for item in dependents),
                         "using_feature_count": len(users)}
        objects[name] = expr
    return [records[key] for key in sorted(records)], objects


def clean(values):
    numbers = [round(float(x), 7) for x in values]
    require(all(map(math.isfinite, numbers)), "invalid_geometry")
    return [x or 0.0 for x in numbers]


def direction(vector):
    norm = math.hypot(*vector)
    require(len(vector) == 3 and math.isfinite(norm) and norm > 0, "invalid_direction")
    sign = next(1 if v > 0 else -1 for v in vector if abs(v) > norm * 1e-9)
    return [sign * v / norm for v in vector]


def envelope(boxes):
    return [min(b[i] for b in boxes) for i in range(3)] + [
        max(b[i] for b in boxes) for i in range(3, 6)]


def cylinder(point, axis, box, radius):
    # UF can choose any point on an axis, in either orientation. Canonicalize
    # both before comparing surfaces across independent NX processes.
    offset = sum(x * y for x, y in zip(point, axis))
    center = clean([x - offset * y for x, y in zip(point, axis)])
    intervals = [(a * lo, a * hi) for a, lo, hi in zip(axis, box[:3], box[3:])]
    span = clean([sum(fn(pair) for pair in intervals) for fn in (min, max)])
    r = clean([radius])[0]
    require(r > 0, "invalid_radius")
    return {"axis": clean(axis), "center_mm": center, "radius_mm": r, "span_mm": span}


def geometry(part, modeling):
    bodies, cylinders, planes = [], [], []
    face_count = 0
    for body in part.Bodies:
        require(len(bodies) < 256 and body.IsSolidBody, "unsupported_body")
        boxes = []
        for face in body.GetFaces():
            face_count += 1
            require(face_count <= 10000, "too_many_faces")
            kind, point, vector, raw_box, radius, _, _ = modeling.AskFaceData(face.Tag)
            box = clean(raw_box)
            require(len(box) == 6 and all(x <= y for x, y in zip(box, box[3:])), "bad_face_box")
            boxes.append(box)
            if kind == 16:  # UF_MODL_CYLINDRICAL_FACE
                cylinders.append(cylinder(point, direction(vector), box, radius))
            elif kind == 22:  # UF_MODL_PLANAR_FACE
                normal = clean(direction(vector))
                if 1.0 in normal and normal.count(0.0) == 2:
                    planes.append({"axis": "xyz"[normal.index(1.0)], "bounds_mm": box})
        require(boxes, "empty_body")
        bodies.append({"face_count": len(boxes), "bounds_mm": envelope(boxes)})
    require(bodies, "no_solid_bodies")
    for records in (bodies, cylinders, planes):
        records.sort(key=lambda row: json.dumps(row, sort_keys=True))
    return {"body_count": len(bodies), "bodies": bodies,
            "bounds_mm": envelope([b["bounds_mm"] for b in bodies]),
            "protected_cylinders": cylinders, "planar_faces": planes}


def snapshot(nx, session, part, path, version):
    features = check_part(nx, session, part, path)
    items, objects = lengths(part)
    model = geometry(part, nx.UF.UFSession.GetUFSession().Modeling)
    return {"nx_version": version, "managed": False, "units": "mm", "feature_count": features,
            "expressions": items, **model}, objects


def save(nx, part):
    status = part.Save(nx.BasePart.SaveComponents.FalseValue,
                       nx.BasePart.CloseAfterSave.FalseValue)
    try:
        require(status.NumberUnsavedParts == 0 and status.NumberUnsavedObjects == 0,
                "incomplete_save")
    finally:
        status.Dispose()
    require(not part.IsModified, "unsaved_part")


def eligible(state, request):
    row = next((e for e in state["expressions"] if e["name"] == request["expression"]), None)
    require(row and row["editable"], "length_not_editable")
    require(row["value_mm"] == request["expected_mm"], "old_value_changed")


def edit(nx, session, part, path, request, before, original):
    eligible(before, request)
    require(not part.IsModified and digest(path) == original, "staged_part_changed")
    check_deadline(request)
    confirm(request, original)
    check_deadline(request)
    current, expressions = snapshot(nx, session, part, path, before["nx_version"])
    require(current == before and not part.IsModified and digest(path) == original,
            "staged_part_changed")
    name = request["expression"]
    expr = expressions[name]
    mark = session.SetUndoMark(nx.Session.MarkVisibility.Visible, "Edit a single length")
    check_deadline(request)
    part.Expressions.EditWithUnits(expr, expr.Units, repr(float(request["value_mm"])))
    require(session.UpdateManager.DoUpdate(mark) == 0, "regeneration_failed")
    after, _ = snapshot(nx, session, part, path, before["nx_version"])
    eligible(after, {**request, "expected_mm": request["value_mm"]})
    require(all(before[key] == after[key] for key in (
        "body_count", "feature_count", "bounds_mm", "protected_cylinders")),
        "protected_geometry_changed")
    require(digest(path) == original, "staged_part_changed")
    check_deadline(request)
    save(nx, part)
    return after


def verify_step(path):
    require(128 < plain(path).st_size <= 256 * 1024 * 1024, "invalid_step_size")
    raw = path.read_bytes().strip()
    require(raw.startswith(b"ISO-10303-21;") and raw.endswith(b"END-ISO-10303-21;"),
            "incomplete_step")
    # Some headless translators can write an exchange file containing no solids.
    # This is a minimum evidence check. Independent import still has to pass.
    require(re.search(rb"=\s*(?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\s*\(", raw)
            and re.search(rb"=\s*ADVANCED_FACE\s*\(", raw), "no_step_solid")


def export_step(nx, session, part, path):
    require(not os.path.lexists(path), "step_exists")
    builder = session.DexManager.CreateStepCreator()
    try:
        builder.ExportAs = nx.StepCreator.ExportAsOption.Ap242
        builder.ExportFrom = nx.StepCreator.ExportFromOption.DisplayPart
        # NX 2512 batch can export just model views when the layer mask is unset.
        # The explicit selection below still restricts output to the checked bodies.
        builder.LayerMask = "1-256"
        # The default FILE_NAME authorisation is not a string on NX 2512.4001.
        builder.Authorization = "For review only"
        builder.InputFile = part.FullPath
        builder.OutputFile = str(path)
        builder.ObjectTypes.Solids = True
        builder.ObjectTypes.Surfaces = False
        builder.ObjectTypes.Curves = False
        builder.ObjectTypes.Annotations = False
        selection = builder.ExportSelectionBlock
        selection.SelectionScope = nx.ObjectSelector.Scope.SelectedObjects
        require(selection.SelectionComp.Add(list(part.Bodies)), "step_selection_failed")
        builder.FileSaveFlag = False
        builder.ProcessHoldFlag = True
        require(builder.Validate() and not os.path.lexists(path), "invalid_step_settings")
        builder.Commit()
    finally:
        builder.Destroy()
    verify_step(path)


def fixture(nx, session, path):
    """Author a solid with a position-driven aperture and five bored surfaces."""
    require(not os.path.lexists(path), "part_exists")
    session.Parts.NewBaseDisplay(str(path), nx.BasePart.Units.Millimeters)
    part = session.Parts.Work
    part.Expressions.CreateWithUnits("port_center_x=0", part.UnitCollection.GetBase("Length"))
    origin = nx.Point3d(0.0, 0.0, 0.0)
    along_x = nx.Vector3d(1.0, 0.0, 0.0)
    along_y = nx.Vector3d(0.0, 1.0, 0.0)
    along_z = nx.Vector3d(0.0, 0.0, 1.0)

    def point(x, z, y=0):
        return nx.Point3d(float(x), float(y), float(z))

    def arc(x, z, radius, quarter=None):
        angle = math.pi / 2
        lo, hi = (0.0, math.tau) if quarter is None else (quarter * angle, (quarter + 1) * angle)
        return part.Curves.CreateArc(point(x, z), along_x, along_z, radius, lo, hi)

    def extrude(curves, seed, vector, start, end, subtract=True):
        mark = session.SetUndoMark(nx.Session.MarkVisibility.Invisible, "Build panel feature")
        section = part.Sections.CreateSection(0.0095, 0.001, 0.5)
        section.AllowSelfIntersection(False)
        rule = part.ScRuleFactory.CreateRuleCurveDumb(curves)
        section.AddToSection([rule], curves[0], nx.NXObject.Null, nx.NXObject.Null,
                             seed, nx.Section.Mode.Create, False)
        builder = part.Features.CreateExtrudeBuilder(nx.Features.Feature.Null)
        try:
            builder.Section = section
            builder.Direction = part.Directions.CreateDirection(
                origin, vector, nx.SmartObject.UpdateOption.WithinModeling)
            builder.Limits.StartExtend.Value.RightHandSide = start
            builder.Limits.EndExtend.Value.RightHandSide = end
            boolean = builder.BooleanOperation
            kinds = nx.GeometricUtilities.BooleanOperation.BooleanType
            boolean.Type = kinds.Subtract if subtract else kinds.Create
            boolean.SetTargetBodies(list(part.Bodies) if subtract else [nx.Body.Null])
            require(builder.CommitFeature() is not None, "fixture_commit_failed")
        finally:
            builder.Destroy()
        require(session.UpdateManager.DoUpdate(mark) == 0 and len(list(part.Bodies)) == 1,
                "fixture_update_failed")
        for curve in curves:
            curve.Blank()

    # Traverse the XZ outline counterclockwise, tangent to four R3 corners.
    line = part.Curves.CreateLine
    outline = [
        line(point(24, -7), point(24, 7)), arc(21, 7, 3.0, 0),
        line(point(21, 10), point(-21, 10)), arc(-21, 7, 3.0, 1),
        line(point(-24, 7), point(-24, -7)), arc(-21, -7, 3.0, 2),
        line(point(-21, -10), point(21, -10)), arc(21, -7, 3.0, 3),
    ]
    extrude(outline, point(24, 0), along_y, "0", "2", subtract=False)
    for x, z, radius, depth in ((-19, 0, 1.6, "3"), (19, 0, 1.6, "3"),
                                (-19, 0, 2.8, "0.6"), (19, 0, 2.8, "0.6"),
                                (-12, 6, 1.0, "3")):
        extrude([arc(x, z, radius)], point(x + radius, z), along_y, "-1", depth)

    # A YZ section with two expression-driven X limits keeps width fixed at 13 mm.
    pts = [point(0, z, y) for z, y in [(-4, -1), (-4, 3), (4, 3), (4, -1)]]
    port = [line(a, b) for a, b in zip(pts, pts[1:] + pts[:1])]
    extrude(port, point(0, -4, 1), along_x, "port_center_x - 6.5", "port_center_x + 6.5")
    return part


def run(nx, job, request):
    op = request["operation"]
    path = job / "part.prt"
    if op == "edit":
        check_deadline(request)
    session = nx.Session.GetSession()
    version = cold_start(nx, session)
    if op == "fixture":
        part = fixture(nx, session, path)
        state, _ = snapshot(nx, session, part, path, version)
        eligible(state, {"expression": "port_center_x", "expected_mm": 0})
        save(nx, part)
        digest(path)
        return state

    original = digest(path)
    part = open_part(session, path)
    before, _ = snapshot(nx, session, part, path, version)
    require(not part.IsModified, "modified_on_open")
    if op == "edit":
        return edit(nx, session, part, path, request, before, original)
    if op == "export":
        export_step(nx, session, part, job / "part.step")
    require(digest(path) == original and not part.IsModified, "read_changed_part")
    return before


def handle(nx, request_path):
    job = request_path.parent
    require(request_path.is_absolute() and request_path.name == "request.json"
            and request_path.resolve(strict=True) == request_path
            and not str(request_path).startswith(("//", "\\\\")), "unsafe_request")
    plain(job, directory=True)
    require(0 < plain(request_path).st_size <= 4096, "invalid_request_size")
    request = json.loads(request_path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    validate(request)
    # State files, existing results and stale translation output never belong to a new job.
    allowed = {"request.json"} if request["operation"] == "fixture" else {"request.json", "part.prt"}
    require({f.name for f in job.iterdir()} == allowed, "unexpected_job_files")
    response = {key: request[key] for key in REQUEST_KEYS}
    try:
        state = run(nx, job, request)
        response.update(status="ok", snapshot=state)
    except Refused as exc:
        response.update(status="error", error_code=str(exc), message="NX declined the operation.")
    except Exception as exc:  # noqa: BLE001 - redact all vendor diagnostics at this boundary.
        # NX exceptions can include paths, IDs, or proprietary feature text.
        code = "unsupported_binding" if isinstance(exc, AttributeError) else "nx_error"
        response.update(status="error", error_code=code, message="Check the local NX installation.")
    encoded = json.dumps(response, sort_keys=True, allow_nan=False).encode("utf-8")
    require(len(encoded) <= 8 * 1024 * 1024, "result_too_large")
    # The parent reads only after this process exits. Exclusive creation prevents replacement.
    with (job / "result.json").open("xb") as stream:
        stream.write(encoded)


def main():
    require(sys.platform == "win32" and len(sys.argv) == 2, "invalid_invocation")
    import NXOpen
    import NXOpen.Features
    import NXOpen.GeometricUtilities
    import NXOpen.UF
    handle(NXOpen, Path(sys.argv[1]))


if __name__ == "__main__":
    main()
