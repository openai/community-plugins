"""Check a native KiCad project and optionally export its fabrication and assembly files.

Uses the standard library and a separately installed KiCad CLI. See references/board-design.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile


DEFAULT_FIELDS = 'Reference,Value,Footprint,Manufacturer,MPN,Datasheet'
MAC_CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inventory(root, *, project=False):
    """Snapshot regular files. Reject links before copying or hashing the targets."""
    hashes = {}
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root)
        if project and ('.git' in rel.parts or path.name == '.DS_Store' or
                        path.name.endswith(('.kicad_prl', '.lck')) or
                        any(p.endswith('-backups') for p in rel.parts)):
            continue
        require(not path.is_symlink(), f'Unexpected symlink: {rel}')
        if path.is_dir():
            continue
        require(path.is_file(), f'Expected regular file: {rel}')
        with path.open('rb') as stream:
            hashes[rel.as_posix()] = hashlib.file_digest(stream, 'sha256').hexdigest()
    return hashes


def read_artifact(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size,
            f'Missing or empty native output: {path.name}')
    return path.read_text(encoding='utf-8-sig')


def confirm_parity(log):
    # A schematic load failure can silently disable parity and leave an empty list.
    require(re.search(r'\bFound 0 schematic parity issues\b', log),
            'KiCad did not confirm a clean schematic parity check. Inspect drc.log.')


def findings(report, kind, source):
    """Require the actual native report sections, even when KiCad exits successfully."""
    require(isinstance(report, dict) and report.get('source') == source,
            f'{kind} report has the wrong source')
    if kind == 'erc':
        sheets = report.get('sheets')
        require(isinstance(sheets, list) and sheets, 'ERC report has no sheets')
        groups = [('violations', sheet) for sheet in sheets]
    else:
        groups = [(key, report) for key in ('violations', 'unconnected_items', 'schematic_parity')]
    counts = {}
    for key, group in groups:
        require(isinstance(group, dict) and isinstance(group.get(key), list),
                f'Missing or invalid {kind} {key} list')
        counts[key] = counts.get(key, 0) + len(group[key])
    return counts


def copper_layers(board):
    """Read the native top-level layer table, ignoring quoted strings and footprint layer lists."""
    depth = 0
    table = False
    row = []
    layers = []
    for match in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()"]+', board):
        token = match[0]
        if token == '(':
            depth += 1
            if table and depth == 3:
                row = []
        elif token == ')':
            if table and depth == 2:
                break
            if table and depth == 3:
                require(len(row) >= 3, 'Malformed board layer table')
                name = row[1].strip('"')
                if name.endswith('.Cu'):
                    layers.append(name)
            depth -= 1
        elif depth == 2 and token == 'layers':
            table = True
        elif table and depth == 3:
            row.append(token)
    expected = ['F.Cu', *(f'In{i}.Cu' for i in range(1, len(layers) - 1)), 'B.Cu']
    require(table and depth == 2 and len(layers) == len(expected) and set(layers) == set(expected),
            'Expected a complete KiCad copper layer stack, including F.Cu and B.Cu')
    return expected


def check_csv(path, fields):
    rows = list(csv.reader(read_artifact(path).splitlines(), strict=True))
    require(len(rows) > 1 and rows[0] == fields, f'Missing rows or incorrect columns in {path.name}')
    seen = set()
    for row in rows[1:]:
        require(len(row) == len(fields) and row[0].strip() and row[0] not in seen,
                f'Invalid or duplicate reference in {path.name}')
        seen.add(row[0])
        if path.name == 'bom.csv':
            require(',' not in row[0] and not re.search(r'\d-\D*\d+$', row[0]),
                    f'Expected one reference per BOM row, got {row[0]}')
        if path.name == 'placements.csv':
            require(row[6].lower() in ('top', 'bottom') and all(math.isfinite(float(v)) for v in row[3:6]),
                    f'Invalid placement for {row[0]}')
    return len(seen)


def fabrication(run, root, board, layers):
    """Plot explicit layers. Check native files before adding them to the shop ZIP."""
    extra = ['F.Mask', 'B.Mask', 'F.Paste', 'B.Paste', 'F.Silkscreen', 'B.Silkscreen', 'Edge.Cuts']
    gerbers, drill = root / 'gerbers', root / 'drill'
    gerbers.mkdir()
    drill.mkdir()
    run('pcb', 'export', 'gerbers', '--layers', ','.join(layers + extra),
        '--no-protel-ext', '--use-drill-file-origin', '-o', str(gerbers) + os.sep, board)
    jobs = list(gerbers.glob('*.gbrjob'))
    require(len(jobs) == 1, 'Expected one KiCad Gerber job. Enable Gerber job file generation.')
    job = json.loads(read_artifact(jobs[0]))
    entries = job['FilesAttributes']
    require(job['GeneralSpecs']['LayerNumber'] == len(layers), 'Gerber stack differs from PCB')
    files = {p.name: p for p in gerbers.glob('*.gbr')}
    require(len(entries) == len(files) and {e['Path'] for e in entries} == set(files),
            'Gerber job and plotted layers differ')
    kinds = [e['FileFunction'].split(',')[0] for e in entries]
    require(kinds.count('Copper') == len(layers) and kinds.count('Profile') == 1
            and kinds.count('SolderMask') == 2, 'Incomplete copper, mask or outline exports')
    for path in files.values():
        data = read_artifact(path)
        require('TF.FileFunction,' in data and data.rstrip().endswith('M02*'), f'Invalid Gerber: {path.name}')
    run('pcb', 'export', 'drill', '--format', 'excellon', '--drill-origin', 'plot',
        '--excellon-units', 'mm', '--excellon-separate-th', '-o', str(drill) + os.sep, board)
    holes = sorted(drill.glob('*.drl'))
    require(holes, 'KiCad produced no drill files. Review hole requirements manually.')
    for path in holes:
        data = read_artifact(path)
        require(data.startswith('M48') and 'METRIC' in data and data.rstrip().endswith('M30'),
                f'Invalid metric Excellon file: {path.name}')
    with zipfile.ZipFile(root / 'fabrication.zip', 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files.values()) + holes:
            archive.write(path, path.name)


def export(run, root, sch, pcb, args, record):
    fields = [f.strip() for f in args.bom_fields.split(',')]
    require(fields[0] == 'Reference' and all(fields) and len(set(fields)) == len(fields) and '*' not in fields,
            'List distinct native BOM fields starting with Reference')
    layers = copper_layers(Path(pcb).read_text(encoding='utf-8'))
    fabrication(run, root, pcb, layers)
    names = ','.join(fields)
    # In KiCad 9, grouping by Reference merges unlike parts sharing a prefix.
    run('sch', 'export', 'bom', '--fields', names, '--labels', names,
        '--exclude-dnp', '-o', str(root / 'bom.csv'), sch)
    run('pcb', 'export', 'pos', '--format', 'csv', '--units', 'mm', '--side', 'both',
        '--use-drill-file-origin', '--exclude-dnp', '-o', str(root / 'placements.csv'), pcb)
    record.update(copper_layers=layers, bom_fields=fields, bom_rows=check_csv(root / 'bom.csv', fields),
                  placement={'units': 'mm', 'origin': 'KiCad drill/place', 'bottom_negate_x': False,
                             'exclude_dnp': True, 'mapping': 'native, supplier mapping not verified',
                             'rows': check_csv(root / 'placements.csv',
                                               ['Ref', 'Val', 'Package', 'PosX', 'PosY', 'Rot', 'Side'])})
    if args.step:
        run('pcb', 'export', 'step', '--drill-origin', '--no-dnp', '--cut-vias-in-body',
            '-o', str(root / 'board.step'), pcb)
        step = read_artifact(root / 'board.step')
        require('ISO-10303-21;' in step and 'END-ISO-10303-21;' in step, 'Incomplete STEP')
        record['step'] = {'origin': 'KiCad drill/place', 'model_coverage': 'unverified',
                          'review': 'Inspect step.log and compare the exported solids to fitted references.'}


def execute(args):
    project = args.project.expanduser().absolute()
    dest = args.directory.expanduser().absolute()
    require(project.suffix == '.kicad_pro' and project.is_file() and not project.is_symlink(),
            'Supply a regular .kicad_pro with a matching schematic and board')
    project = project.resolve()
    require(not dest.exists() and not dest.is_symlink() and not dest.resolve().is_relative_to(project.parent),
            'Choose a new output directory outside the native project')
    cli = args.kicad or shutil.which('kicad-cli') or MAC_CLI
    binary = shutil.which(os.path.expanduser(cli))
    require(binary, 'Install KiCad 9 or 10 and provide --kicad /path/to/kicad-cli')
    binary = str(Path(binary).absolute())
    sch, pcb = (project.with_suffix(ext).name for ext in ('.kicad_sch', '.kicad_pcb'))
    initial = inventory(project.parent, project=True)
    require(all(name in initial for name in (sch, pcb)), 'Matching schematic and PCB must be siblings of the project')
    record = {'schema': 1, 'command': args.command, 'status': 'fail', 'project': project.name,
              'source_sha256': initial, 'checks': {}, 'commands': [],
              'scope': 'Saved project rules and native exports only. Review zone fills, part data, model coverage and shop requirements.'}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.board-', dir=dest.parent) as tmp:
        base = Path(tmp).resolve()
        work, output, reports = base / 'project', base / 'exports', base / 'reports'
        for folder in (work, output, reports):
            folder.mkdir()
        for name in initial:
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project.parent / name, target)
        require(inventory(work) == initial, 'Native source changed while taking a snapshot')

        def run(*command, check=True):
            proc = subprocess.run([binary, *command], cwd=work, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, errors='replace', timeout=300,
                                  env={**os.environ, 'LC_ALL': 'C', 'LANGUAGE': 'C'})
            name = command[0] if len(command) == 1 else command[2] if command[1] == 'export' else command[1]
            (reports / (name + '.log')).write_text((proc.stdout + proc.stderr).replace(str(base), '.'),
                                                   encoding='utf-8')
            record['commands'].append({'args': [s.replace(str(base), '.') for s in command],
                                       'exit_code': proc.returncode})
            if check:
                require(proc.returncode == 0, f'KiCad {name} failed ({proc.returncode}). See {name}.log')
            return proc

        try:
            version = run('version').stdout.strip()
            require(re.match(r'^(9|10)\.\d+\.\d+', version), f'Expected KiCad 9 or 10, got {version!r}')
            record['kicad_version'] = version
            settings = json.loads((work / project.name).read_text(encoding='utf-8'))
            design = settings.get('board', {}).get('design_settings', {})
            erc = settings.get('erc', {})
            require(not design.get('drc_exclusions') and not erc.get('erc_exclusions'),
                    'Review saved ERC or DRC exclusions separately. Automatic export requires an unexcluded check.')
            rules = design.get('rule_severities', {})
            ignored = sorted(k for k, v in rules.items() if v == 'ignore')
            record['ignored_board_rules'] = ignored
            record['ignored_schematic_rules'] = sorted(
                k for k, v in erc.get('rule_severities', {}).items() if v == 'ignore')
            essential = {'unconnected_items', 'net_conflict', 'missing_footprint', 'extra_footprint',
                         'duplicate_footprints', 'footprint_symbol_mismatch', 'shorting_items', 'invalid_outline',
                         'clearance', 'track_width', 'tracks_crossing', 'copper_edge_clearance', 'zones_intersect'}
            require(not essential.intersection(ignored), f'Enable essential board rules: {sorted(essential.intersection(ignored))}')
            errors = []
            for kind, source, options in (('erc', sch, ['sch', 'erc']),
                                          ('drc', pcb, ['pcb', 'drc', '--all-track-errors', '--schematic-parity'])):
                path = reports / (kind + '.json')
                proc = run(*options, '--severity-all', '--exit-code-violations', '--format', 'json',
                           '-o', str(path), source, check=False)
                data = json.loads(read_artifact(path))
                counts = findings(data, kind, source)
                record['checks'][kind] = counts
                if proc.returncode or any(counts.values()):
                    errors.append(f'{kind.upper()} exit {proc.returncode}, {counts}. See {path.name}')
            require(not errors, ' '.join(errors))
            confirm_parity(read_artifact(reports / 'drc.log'))
            if args.command == 'export':
                export(run, output, str(work / sch), str(work / pcb), args, record)
            require(inventory(project.parent, project=True) == initial, 'Project edited during the run. Check the new revision.')
            require(inventory(work, project=True) == initial,
                    'KiCad changed the source snapshot. Save the project in the matching editor first.')
            record['status'] = 'pass'
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, subprocess.TimeoutExpired) as exc:
            record['error'] = str(exc).replace(str(base), '.')
        if record['status'] == 'pass':
            inventory(output)
            for file in output.iterdir():
                file.rename(reports / file.name)
        record['sha256'] = inventory(reports)
        (reports / 'manifest.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n', encoding='utf-8')
        require(not dest.exists() and not dest.is_symlink(), 'Output appeared during execution. Choose another directory.')
        reports.rename(dest)
    return {'status': record['status'], 'directory': str(dest), 'checks': record['checks'],
            'manifest': str(dest / 'manifest.json'), **({'error': record['error']} if 'error' in record else {})}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ('verify', 'export'):
        sub = commands.add_parser(command)
        sub.add_argument('project', type=Path, help='Saved .kicad_pro with sibling schematic and PCB')
        sub.add_argument('directory', type=Path, help='New output directory outside the project')
        sub.add_argument('--kicad', help='Trusted KiCad CLI executable (defaults to PATH or the macOS app)')
        if command == 'export':
            sub.add_argument('--bom-fields', default=DEFAULT_FIELDS, help='Comma-separated native fields, Reference first')
            sub.add_argument('--step', action='store_true', help='Also export STEP at drill origin. Inspect model coverage.')
    try:
        result = execute(parser.parse_args(argv))
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        result = {'status': 'fail', 'error': str(exc)}
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'pass' else 2


if __name__ == '__main__':
    sys.exit(main())
