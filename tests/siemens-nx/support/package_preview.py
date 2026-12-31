"""Create a deterministic local marketplace ZIP outside the installable tree."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
PLUGIN = ROOT / 'plugins/siemens-nx'
NAME = 'siemens-nx-preview'


def build(destination):
    source = json.loads((ROOT / '.agents/plugins/marketplace.json').read_bytes())
    entries = [item for item in source['plugins'] if item['name'] == 'siemens-nx']
    if len(entries) != 1 or entries[0]['source']['path'] != './plugins/siemens-nx':
        raise ValueError('Unexpected catalog entry')
    catalog = dict(name=NAME, interface=dict(displayName='Siemens NX Preview'), plugins=entries)
    version = json.loads((PLUGIN / '.codex-plugin/plugin.json').read_bytes())['version']
    prefix = 'siemens-nx-' + version
    folder = Path(destination).resolve()
    if folder == PLUGIN or PLUGIN in folder.parents:
        raise ValueError('Build outside the installed plugin.')
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        '.agents/plugins/marketplace.json': (json.dumps(catalog, indent=2) + '\n').encode(),
        'README.md': (
            '# Siemens NX preview\n\nFrom this extracted folder, run the following commands.\n\n'
            '    codex plugin marketplace add .\n'
            '    codex plugin add siemens-nx@siemens-nx-preview\n\n'
            'Start a new chat and ask $use-nx to show the 2 mm connector shift. '
            'See [setup and limits](plugins/siemens-nx/README.md) and '
            '[the interactive example](plugins/siemens-nx/examples/port-shift/index.html). '
            'Native NX execution requires separate licensed Windows qualification.\n'
        ).encode(),
    }
    for item in sorted(PLUGIN.rglob('*')):
        if item.is_symlink() or item.name in ('.DS_Store', '.venv', 'node_modules', '__pycache__', '.git'):
            raise ValueError('Unexpected package member ' + item.name)
        if item.is_file():
            key = item.relative_to(ROOT).as_posix()
            if item.name != 'LICENSE' and item.suffix not in (
                '.md', '.mjs', '.json', '.yaml', '.html', '.js', '.css', '.svg', '.step', '.py', '.txt'
            ):
                raise ValueError('Review unexpected package file ' + key)
            files[key] = item.read_bytes()
    files['SHA256SUMS'] = ''.join(hashlib.sha256(data).hexdigest() + '  ' + name + '\n'
                                  for name, data in sorted(files.items())).encode()
    archive = folder / (prefix + '.zip')
    with zipfile.ZipFile(archive, 'x') as package:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(prefix + '/' + name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return archive


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: package_preview.py NEW_OUTPUT_DIRECTORY')
    file = build(sys.argv[1])
    print(hashlib.sha256(file.read_bytes()).hexdigest() + '  ' + str(file))
