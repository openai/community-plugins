"""Build repeatable multi-part CAD handoffs from an editable assembly recipe."""
from __future__ import annotations

import csv
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import unquote

from assembly_catalog.board_guide import board_guide
from cad_backend import environment, executable, runtime_versions
from engineering import (PACKAGE, Refused, digest, hashes, read_json, relative,
                         verify_hashes, write_json)


RECEIPT = 'manifest.json'
REQUIRED = {'assembly.step', 'assembly.glb', 'preview.png', 'viewer.html', 'bom.csv',
            'bom.xlsx', 'measurements.json', 'rebuild.sh', 'README.md',
            'source/design/assembly.json'}
SCRIPTS = ('engineering.py', 'cad_backend.py', 'assembly.py', 'verify_assembly.py', 'verify_geometry.py',
           'compare_assembly.py', 'assembly_fit.py', 'board.py', 'circuit.py', 'exchange.py',
           'rebuild_assembly.sh', 'requirements.txt')
RECIPE_FILES = ('assembly.json', 'handoff.md', 'catalog/parts.csv')
GENERATED = {RECEIPT, 'boards', 'boards.md', 'bom.csv', 'bom.xlsx', 'viewer.html', 'procurement',
             'preview.png', 'measurements.json', 'README.md', 'rebuild.sh'}


def configuration(recipe):
    config = read_json(relative(recipe, 'assembly.json'))
    if not isinstance(config, dict) or not isinstance(config.get('id'), str):
        raise Refused('Expected an assembly recipe object with a design id')
    if (config.get('schema') != 1 or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', config.get('id', ''))
            or not all(isinstance(config.get(key), dict) for key in ('display', 'bom', 'inspection'))):
        raise Refused('Expected a schema 1 assembly recipe with an id, display, bom and inspection')
    method = config['inspection'].get('method', 'declared')
    if method not in ('declared', 'whoop-65'):
        raise Refused('Unsupported assembly inspection method')
    if method == 'whoop-65' and config['inspection'].get('fits', []) != []:
        raise Refused('The whoop-65 inspector does not support inspection.fits. '
                      'Use assembly-fit separately or define the checks in a declared assembly recipe.')
    # Earlier versions ignored inputs/. Upgrading must never silently add
    # private working files to a previously shareable handoff.
    inputs = relative(recipe, 'inputs')
    include = config.get('include_inputs', False)
    if type(include) is not bool:
        raise Refused('include_inputs must be a boolean')
    if inputs.exists() and not include:
        raise Refused('Review inputs/ and set "include_inputs": true in assembly.json to deliver its contents, '
                      'or move private files outside the recipe.')
    if include and not inputs.is_dir():
        raise Refused('Expected a directory for assembly inputs')
    board_guide(recipe, config)
    return config


def copy_sources(source, destination):
    for name in hashes(source):
        if Path(name).name == '.DS_Store':
            continue
        dest = destination / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, dest)


def copy_inputs(source, destination):
    """Carry selected external files without following links or bundling hidden project state."""
    for path in source.iterdir():
        target = destination / path.name
        if path.is_symlink():
            raise Refused(f'Symlink in assembly inputs: {path.name}')
        if (path.name == '.DS_Store' and path.is_file()) or (path.name == '__pycache__' and path.is_dir()):
            continue
        if path.name == '__pycache__' or path.name.startswith('.') or '\\' in path.name:
            raise Refused(f'Remove hidden or nonportable paths from assembly inputs: {path.name}')
        if path.is_dir():
            copy_inputs(path, target)
        elif path.is_file():
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        else:
            raise Refused(f'Expected a regular file in assembly inputs: {path.name}')


def copy_recipe(recipe, destination):
    config = configuration(recipe)
    for name in RECIPE_FILES:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(relative(recipe, name), target)
    guide = relative(recipe, 'boards.md')
    if guide.exists():
        shutil.copyfile(guide, destination / 'boards.md')
    if not relative(recipe, 'geometry/build.py').is_file():
        raise Refused('The recipe requires geometry/build.py')
    procurement = relative(recipe, 'catalog/procurement.json')
    if procurement.exists():
        shutil.copyfile(procurement, destination / 'catalog/procurement.json')
    copy_sources(recipe / 'geometry', destination / 'geometry')
    if (recipe / 'boards').exists():
        copy_sources(relative(recipe, 'boards'), destination / 'boards')
    if config.get('include_inputs'):
        copy_inputs(relative(recipe, 'inputs'), destination / 'inputs')
        if not (destination / 'inputs').is_dir():
            raise Refused('No deliverable files in inputs/')


def initialize(template, output):
    check_destination(output)
    config = configuration(template)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / 'recipe'
        copy_recipe(template, stage)
        stage.rename(output)
    return {'status': 'initialized', 'design': config['id'], 'recipe': str(output)}


def run_stage(runtime, script, output, env, *args, minutes=10):
    try:
        proc = subprocess.run([str(executable(runtime, 'python')), '-E', '-s', '-B', str(script),
                               str(output), *map(str, args)], cwd=output, env=env,
                              capture_output=True, text=True, timeout=60 * minutes)
    except subprocess.TimeoutExpired as exc:
        raise Refused(f'{script.parent.name}/{script.name} timed out after {minutes} minutes') from exc
    if proc.returncode:
        detail = (proc.stderr.strip() or proc.stdout.strip())[-2600:]
        raise Refused(f'{script.parent.name}/{script.name} failed ({proc.returncode})\n{detail}')


def source_copy(recipe, destination, method):
    scripts = destination / 'scripts'
    scripts.mkdir(parents=True)
    extra = ('verify_whoop.py',) if method == 'whoop-65' else ()
    for name in (*SCRIPTS, *extra):
        shutil.copyfile(PACKAGE / 'scripts' / name, scripts / name)
    for folder in ('assembly_catalog', 'assembly_display'):
        copy_sources(PACKAGE / 'scripts' / folder, scripts / folder)
    copy_recipe(recipe, destination / 'design')
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        shutil.copyfile(PACKAGE / name, destination / name)


def unmanaged_sidecars(root, managed, *, workbook=False):
    """Ignore only regular, untracked files created by Finder or by opening the BOM."""
    candidates = list(root.rglob('.DS_Store'))
    if workbook:
        candidates.append(root / '~$bom.xlsx')
    return {p.relative_to(root).as_posix() for p in candidates
            if not p.is_symlink() and p.is_file() and p.relative_to(root).as_posix() not in managed}


def inspect_receipt(output):
    from exchange import check_records

    receipt = read_json(relative(output, RECEIPT))
    if (receipt.get('schema') != 2 or receipt.get('status') != 'pass'
            or not REQUIRED.issubset(receipt.get('sha256', {}))):
        raise Refused('Expected a complete assembly handoff manifest')
    # Finder and Excel can add these files merely by opening a delivered folder.
    # Validate every managed artifact even if a sidecar happens to share its name.
    sidecars = unmanaged_sidecars(output, receipt['sha256'], workbook=True)
    verify_hashes(output, receipt['sha256'], exact=True, exclude=sidecars | {RECEIPT})
    recipe = output / 'source/design'
    if configuration(recipe)['id'] != receipt.get('design'):
        raise Refused('The manifest and recipe refer to different designs')
    records = [record['id'] for record in check_records(recipe)]
    if receipt.get('exchange_records', []) != records:
        raise Refused('The manifest and recipe refer to different exchange records')
    return receipt


def check_report(path):
    report = read_json(path)
    checks = report.get('checks', [])
    if (report.get('status') != 'pass' or not checks or
            any(c.get('status') != 'pass' for c in checks)):
        raise Refused('Assembly measurement failed or is incomplete')
    return report


def check_delivery_links(output):
    with (output / 'bom.csv').open(encoding='utf-8', newline='') as stream:
        links = [row['Source'] for row in csv.DictReader(stream)]
    for name in ('README.md', 'boards.md'):
        if name == 'boards.md' and not (output / name).exists():
            continue
        links.extend(re.findall(r'\[[^\]]*\]\(([^)]+)\)', (output / name).read_text()))
    for link in links:
        target = unquote(link.split('#', 1)[0].strip('<>'))
        if target and not target.startswith(('https://', 'http://')) and not relative(output, target).is_file():
            raise Refused(f'Broken delivered file link: {link}')


def measure(scripts, recipe, method, output, runtime, env, report):
    if method == 'whoop-65':
        run_stage(runtime, scripts / 'verify_whoop.py', output, env, '--report', report)
    else:
        run_stage(runtime, scripts / 'verify_assembly.py', output, env, recipe, '--report', report)
    return check_report(report)


def matches_measurements(fresh, saved, method):
    """Read earlier Whoop reports only after the current, stricter checks pass."""
    if fresh == saved:
        return True
    if method != 'whoop-65' or len(fresh['checks']) != len(saved['checks']):
        return False
    legacy = ('Valid component with the assembled solid count, world bounds within 0.01 mm '
              'and volume within 0.01 mm³')
    checks = []
    for new, old in zip(fresh['checks'], saved['checks']):
        if new['id'].startswith('component-') and old.get('expected') == legacy:
            actual = dict(new['actual'])
            actual.pop('symmetric_difference_mm3')
            actual['max_bounds_error_mm'] = actual.pop('bounds_error_mm')
            new = {**new, 'actual': actual, 'expected': legacy}
        checks.append(new)
    return {**fresh, 'checks': checks} == saved


def verify(output, runtime):
    receipt = inspect_receipt(output)
    runtime_versions(runtime)
    recipe = output / 'source/design'
    method = configuration(recipe)['inspection'].get('method', 'declared')
    scripts = PACKAGE / 'scripts'
    with tempfile.TemporaryDirectory(prefix='assembly-verify-') as tmp:
        env = environment(Path(tmp) / 'state')
        fresh = measure(scripts, recipe, method, output, runtime, env, Path(tmp) / 'measurements.json')
        run_stage(runtime, scripts / 'assembly_catalog/build.py', output, env, recipe, '--check')
        if not matches_measurements(fresh, check_report(output / 'measurements.json'), method):
            raise Refused('New measured result differs from the delivered report')
        check_delivery_links(output)
    return {'status': 'pass', 'handoff': str(output), 'checks': len(fresh['checks']),
            'exchange_records': receipt.get('exchange_records', [])}


def check_destination(output):
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise Refused('Choose a new or empty output directory. The existing handoff is preserved.')


def inspect_step(path, runtime):
    if not path.is_file():
        raise Refused(f'Expected a STEP file: {path}')
    runtime_versions(runtime)
    # Keep CAD kernel diagnostics out of the CLI's JSON stream.
    with tempfile.TemporaryDirectory(prefix='inspect-step-') as tmp:
        stage = Path(tmp)
        run_stage(runtime, PACKAGE / 'scripts/assembly_fit.py', stage, environment(stage / 'state'),
                  '--inspect-step', path)
        return read_json(stage / 'inventory.json')


def fit(fixed, moving, output, runtime, settings):
    """Preserve both passing and failing candidates, separate from final handoffs."""
    check_destination(output)
    runtime_versions(runtime)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.fit-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'result'
        stage.mkdir()
        config = Path(tmp) / 'settings.json'
        write_json(config, settings)
        # Import and hash private copies. An editor can swap an export during
        # the kernel read and restore it before a final checksum comparison.
        sources = {'fixed': fixed, 'moving': moving}
        copies = {}
        for role, source in sources.items():
            folder = Path(tmp) / role
            folder.mkdir()
            copies[role] = shutil.copyfile(source, folder / source.name)
        run_stage(runtime, PACKAGE / 'scripts/assembly_fit.py', stage, environment(Path(tmp) / 'state'),
                  copies['fixed'], copies['moving'], config)
        report = read_json(stage / 'fit.json')
        for role, source in sources.items():
            if digest(source) != report['inputs'][role]['sha256']:
                raise Refused(f'{role} STEP input changed during measurement. Rerun with the current exports.')
        check_destination(output)
        stage.rename(output)
    return {**report['summary'], 'report': str(output / 'fit.json'), 'preview': str(output / 'fit.step')}


def same_review(before, after, step_hashes, *, digest_field=False):
    """Allow only updated references to the same independently compared STEP export."""
    if type(before) is not type(after):
        return False
    if isinstance(before, dict):
        return before.keys() == after.keys() and all(
            same_review(value, after[key], step_hashes, digest_field=digest_field or key.endswith('sha256'))
            for key, value in before.items())
    if isinstance(before, list):
        return len(before) == len(after) and all(
            same_review(a, b, step_hashes, digest_field=digest_field) for a, b in zip(before, after))
    if digest_field and isinstance(before, str) and before in step_hashes:
        return after in step_hashes[before]
    return before == after


def compare(baseline, rebuilt, runtime, env):
    previous = inspect_receipt(baseline)
    if check_report(baseline / 'measurements.json')['checks'] != check_report(rebuilt / 'measurements.json')['checks']:
        raise Refused('Rebuilt assembly differs from the baseline measurements')
    expected = previous['sha256']
    current = hashes(rebuilt, exclude=unmanaged_sidecars(rebuilt, expected, workbook=True) | {RECEIPT})
    if current.keys() != expected.keys():
        raise Refused('Rebuilt file inventory differs from the baseline')
    with tempfile.TemporaryDirectory(prefix='assembly-compare-') as tmp:
        report = Path(tmp) / 'comparison.json'
        run_stage(runtime, PACKAGE / 'scripts/compare_assembly.py', rebuilt, env, baseline, report)
        step_comparison = read_json(report)
    step_hashes = {}
    for name in step_comparison['files']:
        step_hashes.setdefault(expected[name], set()).add(current[name])
    for name, actual in current.items():
        # STEP headers include timestamps, and the measurement report records
        # their raw digests. Exempt only the exports we actually compared.
        if name == 'measurements.json' or name in step_comparison['files']:
            continue
        if name.startswith('reviews/') and name.endswith('.json'):
            if same_review(read_json(baseline / name), read_json(rebuilt / name), step_hashes):
                continue
        if expected[name] != actual:
            raise Refused(f'Rebuilt {name} differs from the baseline')
    return {'status': 'pass', 'baseline_manifest_sha256': digest(baseline / RECEIPT),
            'step_comparison': step_comparison,
            'compared': ['exported geometry checks', 'print meshes', 'colored assembly', 'interactive viewer',
                         'rendered preview', 'BOM workbook and CSV',
                         *(['board reference'] if 'boards.md' in expected else []), 'editable source']}


def build(recipe, output, runtime, baseline=None):
    from exchange import check_records

    if output.is_relative_to(PACKAGE) or output.is_relative_to(recipe) or (baseline and output.is_relative_to(baseline)):
        raise Refused('Choose an output directory outside the plugin, recipe and baseline')
    config = configuration(recipe)
    method = config['inspection'].get('method', 'declared')
    check_destination(output)
    versions = runtime_versions(runtime)
    if baseline:
        baseline_digest = digest(relative(baseline, RECEIPT))
        verify(baseline, runtime)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.assembly-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'delivery'
        source_copy(recipe, stage / 'source', method)
        src = stage / 'source/design'
        scripts = stage / 'source/scripts'
        env = environment(Path(tmp) / 'state')
        # Reject stale results and missing dependencies in the portable copy
        # before executing project code. Check again after generation below.
        if configuration(src) != config:
            raise Refused('Assembly configuration changed while copying the recipe')
        if (recipe / 'inputs/records').exists() and not (src / 'inputs/records').is_dir():
            raise Refused('No deliverable exchange records in inputs/records/')
        check_records(src)
        # Preserve supplied files exactly, even if the generator uses them.
        inputs = hashes(src / 'inputs')
        guide = board_guide(src, config)
        guide_hash = digest(guide) if guide else None
        # A complete recipe can generate several intermediate solids and run
        # its own engineering checks before handing back the final geometry.
        run_stage(runtime, src / 'geometry/build.py', stage, env, minutes=20)
        guide = board_guide(src, config)
        if (digest(guide) if guide else None) != guide_hash:
            raise Refused('boards.md changed during the build')
        for name in sorted(GENERATED):
            target = stage / name
            if target.is_symlink() or target.exists():
                raise Refused(f'Geometry generator wrote reserved handoff path: {name}')
        if (src / 'boards').is_dir():
            copy_sources(src / 'boards', stage / 'boards')
        run_stage(runtime, scripts / 'assembly_catalog/build.py', stage, env, src)
        run_stage(runtime, scripts / 'assembly_display/build.py', stage, env, src)
        checks = measure(scripts, src, method, stage, runtime, env, stage / 'measurements.json')['checks']
        run_stage(runtime, scripts / 'assembly_catalog/build.py', stage, env, src, '--check')
        shutil.copyfile(src / 'handoff.md', stage / 'README.md')
        shutil.copyfile(scripts / 'rebuild_assembly.sh', stage / 'rebuild.sh')
        check_delivery_links(stage)
        records = [record['id'] for record in check_records(src)]
        files = hashes(stage)
        delivered = {name.removeprefix('source/design/inputs/'): value for name, value in files.items()
                     if name.startswith('source/design/inputs/')}
        if delivered != inputs:
            raise Refused('Assembly inputs changed during the build. Write generated results outside inputs/.')
        missing = REQUIRED.difference(files)
        if missing:
            raise Refused('Missing handoff files: ' + ', '.join(sorted(missing)))
        receipt = {'design': config['id'], 'schema': 2, 'status': 'pass', 'runtime': versions, 'sha256': files}
        if records:
            receipt['exchange_records'] = records
        if baseline:
            receipt['reproduction'] = compare(baseline, stage, runtime, env)
            if receipt['reproduction']['baseline_manifest_sha256'] != baseline_digest:
                raise Refused('Baseline changed during rebuild')
        write_json(stage / RECEIPT, receipt)
        # Same-filesystem rename publishes the complete handoff and cannot replace
        # a populated directory. An interrupted build never locks out its retry.
        check_destination(output)
        stage.rename(output)
    return {'status': 'pass', 'design': config['id'], 'handoff': str(output), 'checks': len(checks),
            'exchange_records': records,
            'viewer': str(output / 'viewer.html'), 'bom': str(output / 'bom.xlsx'),
            **({'reproduction': receipt['reproduction']} if baseline else {})}
