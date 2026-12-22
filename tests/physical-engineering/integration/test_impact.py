"""Trace actual v1 records through edits, planned changes and ambiguous histories."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering'
sys.path.insert(0, str(PLUGIN / 'scripts'))
from exchange import record_files


class ImpactTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'design A'
        self.root.mkdir()

    def record(self, rid, inputs, outputs):
        for name in inputs + outputs:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_text('A')
        record_files(self.root, rid, 'Local exercise', inputs, outputs)

    def check(self, *changed, code=2):
        cmd = [sys.executable, '-I', '-S', PLUGIN / 'tools/impact.py', self.root]
        for name in changed:
            cmd.extend(['--changed', name])
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data['status'], 'review_needed' if code else 'no_recorded_impact')
        return data

    def test_edit_reaches_unchanged_consumers_and_preserves_independent_branch(self):
        # Every file has the same content. Only paths AND digests identify an edge.
        self.record('board', ['pcb/board file'], ['board.step', 'bom'])
        self.record('model', ['board.step'], ['mesh'])
        self.record('cost', ['bom'], ['total'])
        self.record('run', ['mesh'], ['trace'])
        self.record('review', ['total', 'trace'], ['decision'])
        self.record('independent', ['part'], ['report'])
        self.assertFalse(self.check(code=0)['affected'])
        self.root = self.root.rename(self.root.parent / 'relocated')
        (self.root / 'pcb/board file').write_text('B')
        data = self.check()
        self.assertEqual(data['no_recorded_impact'], ['independent'])
        by_id = {row['id']: row for row in data['affected']}
        self.assertEqual(sorted(by_id), ['board', 'cost', 'model', 'review', 'run'])
        self.assertEqual(by_id['board']['outputs'], ['board.step', 'bom'])
        self.assertEqual(by_id['board']['reasons'][0]['kind'], 'changed')
        self.assertEqual(by_id['run']['reasons'],
                         [{'kind': 'upstream', 'file': 'pcb/board file', 'cause': 'changed',
                           'chain': ['board', 'model', 'run'], 'via': 'mesh'}])
        self.assertEqual(by_id['review']['reasons'][0]['chain'], ['board', 'cost', 'review'])

    def test_planning_deduplicates_selections_and_retains_multiple_causes(self):
        self.record('a', ['source'], ['export'])
        self.record('b', ['export', 'limit'], ['score'])
        data = self.check('source', 'limit', 'limit', 'new-part')
        self.assertEqual(data, self.check('new-part', 'limit', 'source'))
        self.assertEqual(data['unrecorded'], ['new-part'])
        self.assertEqual(data['affected'][0]['reasons'][0]['kind'], 'selected')
        self.assertEqual([r['file'] for r in data['affected'][1]['reasons']], ['limit', 'source'])
        self.assertEqual(self.check('new-part')['no_recorded_impact'], ['a', 'b'])
        self.assertEqual(self.check(code=0)['no_recorded_impact'], ['a', 'b'])

    def test_deleted_intermediate_and_missing_source(self):
        self.record('a', ['source'], ['export'])
        self.record('b', ['export'], ['mesh'])
        self.record('c', ['mesh'], ['result'])
        (self.root / 'source').unlink()
        (self.root / 'export').unlink()
        data = self.check()
        reasons = data['affected'][-1]['reasons']
        self.assertEqual([(r['cause'], r['file'], r['chain']) for r in reasons],
                         [('missing', 'export', ['b', 'c']), ('missing', 'source', ['a', 'b', 'c'])])

    def test_older_producer_does_not_taint_new_history_at_same_path(self):
        self.record('design-a', ['source-a'], ['part.step'])
        self.record('review-a', ['part.step'], ['old'])
        (self.root / 'part.step').write_text('new export')
        self.record('design-b', ['source-b'], ['part.step'])
        self.record('review-b', ['part.step'], ['new'])
        (self.root / 'source-a').write_text('unrelated new content')
        data = self.check()
        self.assertEqual(data['no_recorded_impact'], ['design-b', 'review-b'])
        self.assertFalse(data['ambiguities'])
        self.assertEqual(data['affected'][1]['reasons'][-1]['chain'], ['design-a', 'review-a'])

    def test_independent_import_at_a_reused_path_has_no_recorded_producer(self):
        self.record('build', ['board'], ['model'])
        (self.root / 'model').write_text('separate imported version')
        self.record('solve', ['model'], ['result'])
        (self.root / 'board').write_text('revision B')
        data = self.check()
        self.assertEqual([row['id'] for row in data['affected']], ['build'])
        self.assertEqual(data['no_recorded_impact'], ['solve'])
        self.assertEqual(data['ambiguities'], [])
        # An explicit path selection, unlike a downstream link, covers all its versions.
        self.assertEqual(self.check('model')['no_recorded_impact'], [])

    def test_same_version_with_two_producers_requires_review(self):
        self.record('a', ['req-a'], ['export'])
        self.record('b', ['req-b'], ['export'])
        self.record('c', ['export'], ['analysis'])
        data = self.check()
        self.assertEqual(data['ambiguities'][0]['kind'], 'multiple_producers')
        self.assertEqual(data['ambiguities'][0]['records'], ['a', 'b'])
        self.assertEqual(data['affected'][-1]['reasons'][0]['cause'], 'ambiguous')
        self.assertEqual(data['no_recorded_impact'], [])

    def test_disconnected_cycles_are_bounded_and_flag_downstream_records(self):
        self.record('a', ['source'], ['export'])
        self.record('b', ['export'], ['source'])
        self.record('c', ['source'], ['report'])
        self.record('d', ['one'], ['two'])
        self.record('e', ['two'], ['one'])
        data = self.check()
        self.assertFalse(data['no_recorded_impact'])
        self.assertEqual(data['ambiguities'], [{'kind': 'cycle', 'chain': ['a', 'b', 'a']},
                                               {'kind': 'cycle', 'chain': ['d', 'e', 'd']}])
        self.assertEqual(data['affected'][2]['reasons'][0]['cause'], 'cycle')
