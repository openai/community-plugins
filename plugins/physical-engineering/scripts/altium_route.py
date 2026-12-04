"""Stage one straight track for review in Altium Designer. See references/altium-routing.md."""

import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import uuid


SCRIPTS = Path(__file__).resolve().with_name('altium_designer')


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError('Duplicate JSON field')
    return dict(pairs)


def request(plan, board_name):
    """Keep project data out of executable source. Integer micrometres avoid locale conversions."""
    if not isinstance(plan, dict) or set(plan) != {'net', 'pins', 'layer', 'width_mm'}:
        raise ValueError('Supply only net, pins, layer and width_mm')
    pins = plan['pins']
    if not (isinstance(pins, list) and len(pins) == 2 and
            all(isinstance(pin, list) and len(pin) == 2 for pin in pins)):
        raise ValueError('Supply two [designator, pad] pairs')
    net = plan['net']
    if not isinstance(net, str):
        raise ValueError('Supply the exact net name')
    names = [net.removeprefix('/'), *pins[0], *pins[1]]
    if not all(isinstance(s, str) and re.fullmatch(r'[A-Za-z0-9_+-]{1,64}', s) for s in names):
        raise ValueError('Use simple ASCII net, designator and pad strings (letters, digits, _, + or -)')
    if [s.lower() for s in pins[0]] == [s.lower() for s in pins[1]]:
        raise ValueError('Choose distinct pads')
    if plan['layer'] not in ('Top Layer', 'Bottom Layer'):
        raise ValueError('Choose Top Layer or Bottom Layer')
    width = plan['width_mm']
    if not (isinstance(width, Decimal) and width.is_finite() and Decimal('0.05') <= width <= 1
            and width == Decimal(int(width * 1000)) / 1000):
        raise ValueError('Use a numeric width_mm from 0.050 to 1.000 in whole micrometres')
    lines = ['PE-ROUTE-1', board_name, net, *pins[0], *pins[1], plan['layer'], str(int(width * 1000))]
    return ('\r\n'.join(lines) + '\r\n').encode('ascii')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(board, plan_path, directory):
    board, plan_path, directory = (p.expanduser() for p in (board, plan_path, directory))
    if (board.suffix.lower() != '.pcbdoc' or board.is_symlink() or not board.is_file()
            or not board.stat().st_size):
        raise ValueError('Choose a saved, nonempty .PcbDoc file')
    if plan_path.is_symlink() or not plan_path.is_file():
        raise ValueError('Choose a regular JSON plan file')
    if (directory.exists() or directory.is_symlink() or
            directory.resolve().is_relative_to(board.resolve().parent)):
        raise ValueError('Choose a new directory outside the source board folder')
    raw = plan_path.read_bytes()
    plan = json.loads(raw.decode('utf-8-sig'), parse_float=Decimal, parse_int=Decimal,
                      object_pairs_hook=unique_keys)
    stem = 'PE-Route-' + uuid.uuid4().hex
    name = stem + '.PcbDoc'
    data = request(plan, name)
    directory = directory.resolve()
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        stage = Path(tmp) / 'route'
        stage.mkdir()
        original = digest(board)
        shutil.copyfile(board, stage / name)
        if digest(stage / name) != original or digest(board) != original:
            raise ValueError('Board changed while copying. Save and close it, then retry.')
        for file in ('Route.PrjScr', 'Route.pas'):
            shutil.copyfile(SCRIPTS / file, stage / file)
        (stage / 'plan.json').write_bytes(raw)
        (stage / (stem + '.route.txt')).write_bytes(data)
        result = {
            'status': 'prepared', 'native_checks': 'not run', 'board': name,
            'source': board.name, 'source_sha256': original,
            'request': stem + '.route.txt', 'script_project': 'Route.PrjScr',
            'next': 'Open the copy in Designer. Run baseline DRC and InspectRoute before considering ApplyRoute.',
        }
        (stage / 'prepared.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        stage.rename(directory)
    return {**result, 'directory': str(directory)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path, help='Saved .PcbDoc (copied as opaque bytes)')
    parser.add_argument('plan', type=Path, help='JSON with net, pins, layer and width_mm')
    parser.add_argument('directory', type=Path, help='New directory outside the board folder')
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.board, args.plan, args.directory), indent=2))
    except (OSError, ValueError, ArithmeticError) as exc:
        print(json.dumps({'status': 'fail', 'error': str(exc)}))
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
