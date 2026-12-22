"""A received static study should survive relocation and support a new decision."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[3] / 'plugins/physical-engineering'


class EngineeringHandoff(unittest.TestCase):
    def test_relocate_rescore_and_revisit_upstream_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            installed = Path(tmp) / 'installed copy'
            shutil.copytree(PLUGIN, installed)
            project = Path(tmp) / 'analysis team'
            project.mkdir()

            def run(script, *args, expected=0):
                # The existing exchange command imports its siblings via the script directory.
                flags = ['-I', '-S'] if script.startswith('tools/') else ['-E', '-B', '-S']
                check = subprocess.run([sys.executable, *flags, installed / script, *args],
                                       cwd=tmp, text=True, capture_output=True, timeout=15)
                self.assertEqual(check.returncode, expected, check.stdout + check.stderr)
                return json.loads(check.stdout)

            def record(name, inputs, output):
                args = [arg for file in inputs for arg in ('--input', file)]
                run('scripts/exchange.py', 'record', project, name, '--source',
                    'Supplied static bracket study A', *args, '--output', output)

            def score():
                observed = json.loads((project / 'report.json').read_text())
                limit = float((project / 'limit-mm').read_text())
                return 'pass' if observed['tip_mm'] <= limit else 'fail'

            (project / 'thickness-mm').write_text('2')
            (project / 'load-case').write_text('clamp base, 5 N at tip, +Z')
            (project / 'report.json').write_text('{"tip_mm": 0.42}')
            (project / 'limit-mm').write_text('0.50')
            record('static', ['thickness-mm', 'load-case'], 'report.json')
            (project / 'decision').write_text(score())
            record('review', ['report.json', 'limit-mm'], 'decision')
            received = Path(tmp) / 'next engineer'
            shutil.copytree(project, received)
            project = received
            self.assertEqual(run('scripts/exchange.py', 'check', project)['status'], 'files_match')
            self.assertEqual(score(), 'pass')

            (project / 'limit-mm').write_text('0.40')
            result = run('tools/impact.py', project, expected=2)
            self.assertEqual([a['id'] for a in result['affected']], ['review'])
            self.assertEqual(score(), 'fail')
            self.assertEqual((project / 'decision').read_text(), 'pass')

            (project / 'thickness-mm').write_text('1.5')
            result = run('tools/impact.py', project, expected=2)
            review = next(a for a in result['affected'] if a['id'] == 'review')
            self.assertIn(['static', 'review'], [r['chain'] for r in review['reasons']])
            (project / 'report.json').write_text('{"tip_mm": 0.10}')
            self.assertIn('changed output report.json',
                          run('scripts/exchange.py', 'check', project, expected=1)['reason'])
            self.assertEqual((Path(tmp) / 'analysis team/report.json').read_text(), '{"tip_mm": 0.42}')
