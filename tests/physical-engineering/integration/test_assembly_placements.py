"""Nested STEP transforms apply once, in order, without moving the imported tree."""
from pathlib import Path
import sys
import tempfile
import unittest

import build123d as bd
import numpy as np

PLUGIN = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering'
sys.path.insert(0, str(PLUGIN / 'scripts'))
from verify_assembly import bounds, nodes


class AssemblyPlacements(unittest.TestCase):
    def test_nested_world_placement_keeps_leaf_identity_and_local_transforms(self):
        plate = bd.Box(2, 4, 6)
        plate.label = 'plate'
        plate.location = bd.Pos(1, 2, 3) * bd.Rot(Y=90)
        mount = bd.Compound(children=[plate], label='mount')
        mount.location = bd.Pos(3, 5, 7) * bd.Rot(X=90)
        root = bd.Compound(children=[mount], label='fixture')
        root.location = bd.Pos(10, 2, -3) * bd.Rot(Z=90)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fixture.step'
            bd.export_step(root, path)
            tree = bd.import_step(path)
        original = [tree, *tree.descendants]
        local = [item.location for item in original]
        visits = list(nodes(tree))
        # STEP may wrap a placed root in another assembly node.
        self.assertEqual([key[-3:] for key, _, leaf in visits if leaf], [('fixture', 'mount', 'plate')])
        # Analytic world center (8, 6, 6), with the original Y and Z spans exchanged.
        for _, placed, _ in visits:
            np.testing.assert_allclose(bounds(placed), [[7, 3, 4], [9, 9, 8]], atol=1e-6, rtol=0)
        self.assertEqual([item.location for item in original], local)
