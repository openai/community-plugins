"""Host-independent contract tests. Doubles do not qualify Siemens NX."""
import hashlib
import importlib.util
import json
import math
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
from unittest.mock import Mock, patch

JOURNAL = Path(__file__).resolve().parents[2] / "plugins/siemens-nx/runtime/nx_journal.py"
spec = importlib.util.spec_from_file_location("nx_journal", JOURNAL)
journal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(journal)
RID = "a23c" * 8
NOW_MS = 1_900_000_000_000
EDIT = {"schema": 1, "request_id": RID, "operation": "edit", "expression": "port_center_x",
        "value_mm": 2, "expected_mm": 0, "expires_ms": NOW_MS + 600_000}
MM = Obj(Tag=101)
BOX = [-24, 0, -10, 24, 2, 10]


class Items(list):
    """A collection with the same iteration semantics as the NXOpen collections."""


def provider(path):
    """Construct just the members touched by this journal. No generated SDK stubs."""
    part = Obj(Tag=87, IsModified=False, FullPath=str(path), IsFullyLoaded=True, PartUnits="mm",
               UnitCollection=Obj(GetBase=lambda measure: MM if measure == "Length" else None),
               ComponentAssembly=Obj(RootComponent=None))
    feature = Obj(FeatureType="EXTRUDE", OwningPart=part, GetParents=list,
                  GetFeatureErrorMessages=list, GetFeatureWarningMessages=list)
    part.Features = Items([feature])
    expr = Obj(Units=MM, Name="port_center_x", Value=0.0, Type="Number",
               IsInterpartExpression=False, RightHandSide="0", IsUserLocked=False,
               IsGeometricExpression=False, IsMeasurementExpression=False, IsNoEdit=False,
               IsNoUpdate=False, IsRightHandSideLockedFromEdit=False, IsMassManagementExp=False,
               GetReferencingExpressions=lambda: [Obj(Name="p2", OwningPart=part),
                                                   Obj(Name="p1", OwningPart=part)],
               GetUsingFeatures=list)
    part.Expressions = Items([expr])
    part.Expressions.GetInterpartReferences = list

    def set_length(item, unit, text):
        assert item is expr and unit is MM
        expr.Value = float(text)
        expr.RightHandSide = text
        part.IsModified = True

    part.Expressions.EditWithUnits = Mock(side_effect=set_length)
    faces = [Obj(Tag=1), Obj(Tag=2)]
    part.Bodies = [Obj(IsSolidBody=True, GetFaces=lambda: faces)]

    def face_data(tag):
        if tag == 1:
            return 22, [0, 0, 0], [0, 1, 0], BOX, 0, 0, 1
        return 16, [-19, 50, 0], [0, -1, 0], [-20.6, 0.6, -1.6, -17.4, 2, 1.6], 1.6, 0, 1

    model = Obj(AskFaceData=Mock(side_effect=face_data))
    active = Obj(IsUgmanagerActive=Mock(return_value=False))
    options = Obj(GetInterpartData=lambda: (False, "all"), SetInterpartData=Mock())
    parts = Items()
    parts.LoadOptions, parts.Work, parts.Display = options, None, None
    load = Obj(NumberUnloadedParts=0, Dispose=Mock())
    saved = Obj(NumberUnsavedParts=0, NumberUnsavedObjects=0, Dispose=Mock())

    def open_display(file):
        assert file == str(path)
        parts.Work = parts.Display = part
        parts.append(part)
        return part, load

    def save(save_components, close):
        assert not save_components and not close
        path.write_bytes(b"new part bytes")
        part.IsModified = False
        return saved

    part.Save = Mock(side_effect=save)
    parts.OpenBaseDisplay = Mock(side_effect=open_display)
    session = Obj(IsBatch=True, Parts=parts, FullReleaseNumber="NX 2512.0.0.6001",
                  SetUndoMark=Mock(return_value=3), UpdateManager=Obj(DoUpdate=Mock(return_value=0)))
    nx = Obj(Session=Obj(GetSession=lambda: session, MarkVisibility=Obj(Visible=1, Invisible=2)),
             UF=Obj(Uf=lambda: active, UFSession=Obj(GetUFSession=lambda: Obj(Modeling=model))),
             BasePart=Obj(Units=Obj(Millimeters="mm"), SaveComponents=Obj(FalseValue=False),
                          CloseAfterSave=Obj(FalseValue=False)),
             LoadOptions=Obj(LoadComponents=Obj(NotSet="none")))
    return Obj(nx=nx, session=session, part=part, expr=expr, model=model, active=active, load=load,
               saved=saved, parts=parts, feature=feature)


class JournalTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.job = Path(self.scratch.name).resolve()
        self.path = self.job / "part.prt"
        self.path.write_bytes(b"staged part bytes")
        self.p = provider(self.path)
        clock = patch.object(journal.time, "time_ns", return_value=NOW_MS * 1_000_000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.prompt = Mock(return_value=6)
        fake = Obj(user32=Obj(MessageBoxW=self.prompt))
        context = patch.object(journal.ctypes, "windll", fake, create=True)
        context.start()
        self.addCleanup(context.stop)

    def invoke(self, op="edit", **extra):
        request = dict(EDIT) if op == "edit" else {"schema": 1, "request_id": RID, "operation": op}
        request.update(extra)
        request_path = self.job / "request.json"
        request_path.write_text(json.dumps(request), encoding="utf-8")
        journal.handle(self.p.nx, request_path)
        result = json.loads((self.job / "result.json").read_text(encoding="utf-8"))
        self.assertEqual((result["schema"], result["request_id"], result["operation"]), (1, RID, op))
        return result

    def test_request_shape_limits_and_injection(self):
        journal.validate(EDIT)
        with self.assertRaisesRegex(journal.Refused, "unexpected_fields"):
            journal.validate({key: value for key, value in EDIT.items() if key != "expires_ms"})
        for change in ({"schema": True}, {"operation": "macro"}, {"request_id": "x" * 32},
                       {"expires_ms": True}, {"expires_ms": 1.0}, {"expires_ms": "0"},
                       {"value_mm": True}, {"value_mm": "1+1"}, {"value_mm": float("nan")},
                       {"value_mm": float("inf")}, {"value_mm": 101}, {"value_mm": 1e-7},
                       {"expected_mm": 10001, "value_mm": 9999}, {"expression": "a\n"},
                       {"expression": "a = 0"}, {"expression": "x" * 65}, {"skip": True},
                       {"path": "../source.prt"}, {"operation": "inspect"}):
            with self.subTest(change=change), self.assertRaises(journal.Refused):
                journal.validate({**EDIT, **change})
        with self.assertRaisesRegex(journal.Refused, "duplicate_key"):
            json.loads('{"operation":"inspect","operation":"edit"}',
                       object_pairs_hook=journal.unique_keys)

    def test_inspect_reports_deterministic_metadata_and_never_writes(self):
        state = self.invoke("inspect")["snapshot"]
        self.assertEqual(state["nx_version"], "2512.0.0.6001")
        self.assertEqual(state["bounds_mm"], BOX)
        self.assertEqual(state["expressions"], [
            {"name": "port_center_x", "value_mm": 0, "editable": True,
                 "referenced_by": ["p1", "p2"], "using_feature_count": 0}])
        self.assertEqual(state["protected_cylinders"], [
            {"axis": [0, 1, 0], "center_mm": [-19, 0, 0], "radius_mm": 1.6, "span_mm": [0.6, 2]}])
        self.assertEqual(state["planar_faces"], [{"axis": "y", "bounds_mm": BOX}])
        self.p.load.Dispose.assert_called_once()
        self.p.part.Save.assert_not_called()
        self.prompt.assert_not_called()
        self.assertEqual(self.path.read_bytes(), b"staged part bytes")

    def test_edit_is_single_literal_after_default_no_prompt(self):
        result = self.invoke()
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["snapshot"]["expressions"][0]["value_mm"], 2)
        self.prompt.assert_called_once()
        _, message, _, flags = self.prompt.call_args.args
        self.assertTrue(flags & 0x100)
        for token in ("port_center_x", "0 mm", "2 mm", RID,
                      hashlib.sha256(b"staged part bytes").hexdigest()):
            self.assertIn(token, message)
        self.p.part.Expressions.EditWithUnits.assert_called_once_with(self.p.expr, MM, "2.0")
        self.p.session.UpdateManager.DoUpdate.assert_called_once_with(3)
        self.p.part.Save.assert_called_once_with(False, False)
        self.p.saved.Dispose.assert_called_once()
        self.assertEqual(self.path.read_bytes(), b"new part bytes")

    def test_rejects_expired_or_overlong_plan_before_open(self):
        for deadline, code in ((NOW_MS, "plan_expired"), (NOW_MS + 600_001, "invalid_deadline")):
            self.assertEqual(self.invoke(expires_ms=deadline)["error_code"], code)
            self.p.parts.OpenBaseDisplay.assert_not_called()
            self.prompt.assert_not_called()
            (self.job / "result.json").unlink()

    def test_confirmation_after_deadline_cannot_authorize_an_edit(self):
        def late_yes(*args):
            self.clock.return_value = EDIT["expires_ms"] * 1_000_000
            return 6

        self.prompt.side_effect = late_yes
        self.assertEqual(self.invoke()["error_code"], "plan_expired")
        self.prompt.assert_called_once()
        self.p.session.SetUndoMark.assert_not_called()
        self.p.part.Expressions.EditWithUnits.assert_not_called()
        self.p.part.Save.assert_not_called()
        self.assertEqual(self.path.read_bytes(), b"staged part bytes")

    def test_deadline_checked_before_prompt_change_and_save(self):
        for phase in ("open", "mark", "regeneration"):
            with self.subTest(phase=phase):
                self.p = provider(self.path)
                self.prompt.reset_mock()
                self.clock.return_value = NOW_MS * 1_000_000
                method = {"open": self.p.parts.OpenBaseDisplay, "mark": self.p.session.SetUndoMark,
                          "regeneration": self.p.session.UpdateManager.DoUpdate}[phase]
                original = method.side_effect

                def expire(*args, call=original, result=method.return_value):
                    self.clock.return_value = (EDIT["expires_ms"] + 1) * 1_000_000
                    return call(*args) if call else result

                method.side_effect = expire
                self.assertEqual(self.invoke()["error_code"], "plan_expired")
                self.assertEqual(self.prompt.called, phase != "open")
                self.assertEqual(self.p.part.Expressions.EditWithUnits.called, phase == "regeneration")
                self.p.part.Save.assert_not_called()
                self.assertEqual(self.path.read_bytes(), b"staged part bytes")
                (self.job / "result.json").unlink()

    def test_prompt_denied_unavailable_or_bytes_swapped(self):
        def swap(*args):
            self.path.write_bytes(b"unrelated")
            return 6

        for effect, code in ((lambda *args: 7, "confirmation_declined"),
                             (OSError(), "confirmation_unavailable"), (swap, "staged_part_changed")):
            with self.subTest(code=code):
                self.p = provider(self.path)
                self.prompt.side_effect = effect
                self.assertEqual(self.invoke()["error_code"], code)
                self.p.part.Expressions.EditWithUnits.assert_not_called()
                self.p.part.Save.assert_not_called()
                (self.job / "result.json").unlink()

    def test_rechecks_active_dependencies_after_confirmation(self):
        def lock(*args):
            self.p.expr.IsUserLocked = True
            return 6

        self.prompt.side_effect = lock
        self.assertEqual(self.invoke()["error_code"], "staged_part_changed")
        self.p.part.Expressions.EditWithUnits.assert_not_called()

    def test_unsafe_and_uncheckable_contexts_fail_closed(self):
        expectations = [
            ("managed_session", lambda p: setattr(p.active.IsUgmanagerActive, "return_value", True)),
            ("unsupported_nx_release", lambda p: setattr(p.session, "FullReleaseNumber", "2506")),
            ("nonempty_or_interactive_session", lambda p: setattr(p.session, "IsBatch", False)),
            ("nonempty_or_interactive_session", lambda p: p.parts.append(p.part)),
            ("incomplete_open", lambda p: setattr(p.load, "NumberUnloadedParts", 1)),
            ("assembly_not_supported", lambda p: setattr(p.part.ComponentAssembly, "RootComponent", 1)),
            ("requires_loaded_mm_part", lambda p: setattr(p.part, "PartUnits", "in")),
            ("requires_loaded_mm_part", lambda p: setattr(p.part, "IsFullyLoaded", False)),
            ("modified_on_open", lambda p: setattr(p.part, "IsModified", True)),
            ("unexpected_part", lambda p: setattr(p.part, "FullPath", "C:/private.prt")),
            ("linked_feature", lambda p: setattr(p.feature, "FeatureType", "WAVE_LINK")),
            ("interpart_reference", lambda p: setattr(p.part.Expressions, "GetInterpartReferences",
                                                     lambda: ["a.prt"])),
            ("interpart_expression", lambda p: setattr(p.expr, "IsInterpartExpression", True)),
            ("external_parent", lambda p: setattr(p.feature, "GetParents",
                                                  lambda: [Obj(OwningPart=Obj(Tag=99))])),
            ("external_dependency", lambda p: setattr(p.expr, "GetUsingFeatures",
                                                      lambda: [Obj(OwningPart=Obj(Tag=99))])),
            ("feature_errors", lambda p: setattr(p.feature, "GetFeatureErrorMessages",
                                                 lambda: ["secret label"])),
            ("feature_warnings", lambda p: setattr(p.feature, "GetFeatureWarningMessages",
                                                   lambda: ["secret label"])),
            ("unsupported_body", lambda p: setattr(p.part.Bodies[0], "IsSolidBody", False)),
            ("unsupported_binding", lambda p: delattr(p.expr, "IsNoEdit")),
            ("length_not_editable", lambda p: setattr(p.expr, "RightHandSide", "1 - 1")),
            ("length_not_editable", lambda p: setattr(p.expr, "GetReferencingExpressions", list)),
            ("length_not_editable", lambda p: setattr(p.expr, "Units", None)),
            ("length_not_editable", lambda p: setattr(p.expr, "Units", Obj(Tag=777))),
            ("length_not_editable", lambda p: setattr(p.expr, "Name", "p4")),
            ("ambiguous_expression", lambda p: p.part.Expressions.append(p.expr)),
        ]
        for flag in ("IsNoEdit", "IsNoUpdate", "IsMeasurementExpression", "IsGeometricExpression",
                     "IsUserLocked", "IsRightHandSideLockedFromEdit", "IsMassManagementExp"):
            expectations.append(("length_not_editable", lambda p, f=flag: setattr(p.expr, f, True)))
        for code, modify in expectations:
            with self.subTest(code=code):
                self.p = provider(self.path)
                modify(self.p)
                result = self.invoke()
                self.assertEqual(result["error_code"], code)
                self.assertNotIn("secret label", json.dumps(result))
                self.prompt.assert_not_called()
                self.p.part.Save.assert_not_called()
                (self.job / "result.json").unlink()

    def test_stale_expected_value(self):
        self.assertEqual(self.invoke(expected_mm=0.0000001)["error_code"], "old_value_changed")
        self.prompt.assert_not_called()

    def test_regeneration_and_save_status_checked(self):
        self.p.session.UpdateManager.DoUpdate.return_value = 1
        self.assertEqual(self.invoke()["error_code"], "regeneration_failed")
        self.p.part.Save.assert_not_called()
        (self.job / "result.json").unlink()
        self.p = provider(self.path)
        self.p.saved.NumberUnsavedObjects = 1
        self.assertEqual(self.invoke()["error_code"], "incomplete_save")
        self.p.saved.Dispose.assert_called_once()

    def test_changed_cylinder_cancels_before_save(self):
        original = self.p.model.AskFaceData.side_effect

        def drift(tag):
            data = list(original(tag))
            if tag == 2 and self.p.part.IsModified:
                data[4] = 1.7
            return data

        self.p.model.AskFaceData.side_effect = drift
        self.assertEqual(self.invoke()["error_code"], "protected_geometry_changed")
        self.p.part.Save.assert_not_called()

    def test_new_jobs_only_and_no_hardlinked_staged_input(self):
        result = self.job / "result.json"
        result.write_bytes(b"keep")
        with self.assertRaisesRegex(journal.Refused, "unexpected_job_files"):
            self.invoke()
        self.assertEqual(result.read_bytes(), b"keep")
        result.unlink()
        with TemporaryDirectory(dir=self.job.parent) as other:
            os.link(self.path, Path(other) / "original.prt")
            self.assertEqual(self.invoke()["error_code"], "unsafe_file")
        self.assertEqual(self.path.read_bytes(), b"staged part bytes")

    def test_no_solid_or_truncated_step_is_rejected(self):
        path = self.job / "part.step"
        header = b"ISO-10303-21;\n" + b" " * 140
        records = b"#1 = MANIFOLD_SOLID_BREP('',#2);\n#3 = ADVANCED_FACE('',(),#4,.T.);\n"
        end = b"END-ISO-10303-21;"
        for content in (header + end, header + records, b"", header + records[36:] + end):
            path.write_bytes(content)
            with self.assertRaises(journal.Refused):
                journal.verify_step(path)
        path.write_bytes(header + records + end)
        journal.verify_step(path)
        with self.assertRaisesRegex(journal.Refused, "step_exists"):
            journal.export_step(self.p.nx, self.p.session, self.p.part, path)

    def test_export_selects_only_solids_and_destroys_builder(self):
        path = self.job / "part.step"
        self.p.nx.StepCreator = Obj(ExportAsOption=Obj(Ap242="242"),
                                    ExportFromOption=Obj(DisplayPart="display"))
        self.p.nx.ObjectSelector = Obj(Scope=Obj(SelectedObjects="selected"))

        def translate():
            # FILE_NAME.authorisation must be a string before the translator runs.
            self.assertEqual(builder.Authorization, "For review only")
            # NX 2512 can report a successful translation with only view records.
            records = b"#1=CAMERA_MODEL_D3('View',#2,#3);"
            if builder.LayerMask == "1-256":
                records = b"#1=MANIFOLD_SOLID_BREP('',#2);#2=ADVANCED_FACE('',(),#3,.T.);"
            path.write_bytes(b"ISO-10303-21;\n" + b" " * 140 + records + b"END-ISO-10303-21;")

        builder = Obj(ObjectTypes=Obj(), ExportSelectionBlock=Obj(SelectionComp=Mock()),
                      LayerMask="", Authorization="", Validate=lambda: True,
                      Commit=Mock(side_effect=translate), Destroy=Mock())
        self.p.session.DexManager = Obj(CreateStepCreator=lambda: builder)
        self.assertEqual(self.invoke("export")["status"], "ok")
        self.assertEqual((builder.ExportAs, builder.OutputFile, builder.ProcessHoldFlag),
                         ("242", str(path), True))
        self.assertEqual(builder.LayerMask, "1-256")
        self.assertEqual(builder.ExportSelectionBlock.SelectionScope, "selected")
        self.assertEqual(vars(builder.ObjectTypes),
                         {"Solids": True, "Surfaces": False, "Curves": False, "Annotations": False})
        builder.ExportSelectionBlock.SelectionComp.Add.assert_called_once_with(self.p.part.Bodies)
        builder.Destroy.assert_called_once()
        self.p.part.Save.assert_not_called()

    def test_axis_canonicalization_handles_oblique_cylinders(self):
        a = journal.direction([1, -1, 0])
        b = journal.direction([-2, 2, 0])
        left = journal.cylinder([2, 2, 1], a, [-2, -2, 0, 6, 6, 2], 0.5)
        right = journal.cylinder([10, -6, 1], b, [-2, -2, 0, 6, 6, 2], 0.5)
        self.assertEqual(left, right)
        self.assertEqual(left["center_mm"], [2.0, 2.0, 1.0])
        self.assertAlmostEqual(left["span_mm"][0], -8 / math.sqrt(2))

    def test_fixture_creates_seven_associative_panel_features(self):
        p, nx = self.p, self.p.nx
        self.path.unlink()
        p.parts.NewBaseDisplay = lambda path, units: p.parts.OpenBaseDisplay(path)[0]
        p.part.Expressions.CreateWithUnits = Mock()
        nx.Point3d = nx.Vector3d = lambda x, y, z: (x, y, z)
        nx.Section = Obj(Mode=Obj(Create="create"))
        nx.SmartObject = Obj(UpdateOption=Obj(WithinModeling=True))
        nx.NXObject = nx.Body = Obj(Null=None)
        nx.Features = Obj(Feature=Obj(Null=None))
        nx.GeometricUtilities = Obj(BooleanOperation=Obj(
            BooleanType=Obj(Create="create", Subtract="subtract")))
        lines, arcs, builds = [], [], []

        def curve(store, args):
            store.append(args)
            return Obj(Blank=Mock())

        p.part.Curves = Obj(CreateLine=lambda *args: curve(lines, args),
                            CreateArc=lambda *args: curve(arcs, args))
        p.part.Sections = Obj(CreateSection=lambda *args: Mock())
        p.part.ScRuleFactory = Obj(CreateRuleCurveDumb=lambda curves: curves)
        p.part.Directions = Obj(CreateDirection=lambda origin, direction, update: direction)
        body = p.part.Bodies.pop()

        def builder(feature):
            b = Obj(BooleanOperation=Obj(SetTargetBodies=Mock()), Destroy=Mock(),
                    Limits=Obj(StartExtend=Obj(Value=Obj()), EndExtend=Obj(Value=Obj())))

            def commit():
                if not p.part.Bodies:
                    p.part.Bodies.append(body)
                builds.append(b)
                return p.feature

            b.CommitFeature = commit
            return b

        p.part.Features.CreateExtrudeBuilder = builder
        self.assertEqual(self.invoke("fixture")["status"], "ok")
        p.part.Expressions.CreateWithUnits.assert_called_once_with("port_center_x=0", MM)
        self.assertEqual(len(builds), 7)
        self.assertEqual([b.BooleanOperation.Type for b in builds], ["create"] + ["subtract"] * 6)
        self.assertEqual([b.Direction for b in builds], [(0, 1, 0)] * 6 + [(1, 0, 0)])
        self.assertEqual([b.Limits.StartExtend.Value.RightHandSide for b in builds],
                         ["0", "-1", "-1", "-1", "-1", "-1", "port_center_x - 6.5"])
        self.assertEqual([b.Limits.EndExtend.Value.RightHandSide for b in builds],
                         ["2", "3", "3", "0.6", "0.6", "3", "port_center_x + 6.5"])
        self.assertEqual([(a[0], a[3]) for a in arcs], [
            ((21, 0, 7), 3), ((-21, 0, 7), 3), ((-21, 0, -7), 3), ((21, 0, -7), 3),
            ((-19, 0, 0), 1.6), ((19, 0, 0), 1.6), ((-19, 0, 0), 2.8),
            ((19, 0, 0), 2.8), ((-12, 0, 6), 1)])
        self.assertEqual([line[0] for line in lines[-4:]],
                         [(0, -1, -4), (0, 3, -4), (0, 3, 4), (0, -1, 4)])
        self.assertEqual(p.session.UpdateManager.DoUpdate.call_count, 7)
        for b in builds:
            b.Destroy.assert_called_once()
        p.part.Save.assert_called_once_with(False, False)
        self.prompt.assert_not_called()


if __name__ == "__main__":
    unittest.main()
