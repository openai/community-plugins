"""Cold package checks; no host install, network access or third-party modules."""
import json
from pathlib import Path
import re
import unittest
ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / 'plugins/git-graph'


class PackageTests(unittest.TestCase):
    def test_manifests_assets_and_entrypoints(self):
        native = json.loads((PLUGIN/'.codex-plugin/plugin.json').read_text())
        legacy = json.loads((PLUGIN/'plugin.json').read_text())
        self.assertEqual(native['name'],'git-graph')
        self.assertEqual(native['version'],legacy['version'])
        self.assertEqual(native['version'],'1.0.11')
        self.assertEqual(native['author']['name'],'yuyu5333')
        self.assertEqual(native['license'],'MIT')
        self.assertEqual(native['skills'],'./skills/')
        self.assertEqual(native['mcpServers'],'./.mcp.json')
        self.assertEqual(native['interface']['capabilities'],['Interactive','Read'])
        for key in ('logo','composerIcon'):
            self.assertTrue((PLUGIN/native['interface'][key]).is_file())
        server=json.loads((PLUGIN/'.mcp.json').read_text())['mcpServers']['graph']
        self.assertEqual(server,{'command':'python3','args':['-I','-B','./panel/server.py'],'cwd':'.'})
        compat=json.loads((PLUGIN/'mcp.json').read_text())['mcpServers']['graph']
        self.assertEqual(compat['args'],['-I','-B','${PLUGIN_ROOT}/panel/server.py'])
        self.assertTrue((PLUGIN/'skills/open-git-graph/SKILL.md').is_file())
        self.assertIn('yuyu5333',(PLUGIN/'LICENSE').read_text())
        self.assertFalse((PLUGIN/'install.sh').exists())

    def test_cold_docs_and_no_generated_private_files(self):
        docs=(PLUGIN/'README.md').read_text()
        for text in ('First safe prompt','Prerequisites','authentication','includeTurns:false',
                     'trusted local','unverified','npm run test:git-graph','loopback'):
            self.assertIn(text,docs)
        forbidden=re.compile(r'/(?:Users|home)/[^/]+/|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY')
        for file in PLUGIN.rglob('*'):
            self.assertFalse(file.is_symlink(),file)
            if not file.is_file(): continue
            self.assertNotIn(file.suffix,('.pyc','.log'),file)
            self.assertNotIn('__pycache__',file.parts,file)
            self.assertIsNone(forbidden.search(file.read_text()),file)
