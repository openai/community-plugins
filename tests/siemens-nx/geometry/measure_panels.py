"""Compare the shipped panels with independent solids from the drawing dimensions."""
import json
import runpy
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

PLUGIN = Path(__file__).resolve().parents[3] / 'plugins/siemens-nx'
fit = runpy.run_path(str(PLUGIN / 'runtime/check_fit.py'))


def box(left, right, bottom, top):
    return BRepPrimAPI_MakeBox(gp_Pnt(left, 0, bottom), right - left, 2, top - bottom).Shape()


def cylinder(x, z, radius, depth=2):
    axis = gp_Ax2(gp_Pnt(x, 0, z), gp_Dir(0, 1, 0))
    return BRepPrimAPI_MakeCylinder(axis, radius, depth).Shape()


def boolean(operation):
    if not operation.IsDone() or operation.Shape().IsNull() or not BRepCheck_Analyzer(operation.Shape()).IsValid():
        raise ValueError('Incomplete solid comparison')
    return operation.Shape()


def stock():
    # Use overlapping slabs and arcs instead of the generator's filleted block.
    plate = boolean(BRepAlgoAPI_Fuse(box(-24, 24, -7, 7), box(-21, 21, -10, 10)))
    for x in (-21, 21):
        for z in (-7, 7):
            plate = boolean(BRepAlgoAPI_Fuse(plate, cylinder(x, z, 3)))
    for x in (-19, 19):
        plate = boolean(BRepAlgoAPI_Cut(plate, cylinder(x, 0, 1.6)))
        plate = boolean(BRepAlgoAPI_Cut(plate, cylinder(x, 0, 2.8, .6)))
    return boolean(BRepAlgoAPI_Cut(plate, cylinder(-12, 6, 1)))


def delta(a, b):
    it = TopExp_Explorer(boolean(BRepAlgoAPI_Cut(a, b)), TopAbs_SOLID)
    pieces = []
    while it.More():
        pieces.append(fit['volume'](it.Current()))
        it.Next()
    return sorted(pieces)


if __name__ == '__main__':
    plate = stock()
    panels = {}
    changes = {}
    for key, left, right in [('a', -6.5, 6.5), ('contact', -6, 7), ('limit', -5.5, 7.5),
                             ('b', -4.5, 8.5), ('wide', -8, 8)]:
        source = PLUGIN / 'examples/port-shift/step' / f'panel-{key}.step'
        actual = fit['reopen'](fit['read'](source), 'panel', 1)[0][1]
        required = boolean(BRepAlgoAPI_Cut(plate, box(left, right, -4, 4)))
        panels[key] = actual
        changes[key] = dict(missing=delta(required, actual), extra=delta(actual, required),
                            removed=delta(panels['a'], actual), added=delta(actual, panels['a']))
    print(json.dumps(changes, allow_nan=False))
