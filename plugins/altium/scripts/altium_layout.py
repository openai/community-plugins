"""Stage component moves or two-pad PCB routes for review in Altium Designer."""

from decimal import Decimal
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import altium_route
finally:
    sys.path.pop(0)


def microns(value, low=-1_000_000, high=1_000_000):
    if isinstance(value, Decimal) and value.is_finite() and low / Decimal(1000) <= value <= high / Decimal(1000):
        integer = int(value * 1000)
        if Decimal(integer) / 1000 == value:
            return integer
    raise ValueError(f'Expected a numeric dimension in mm, in whole micrometres between {low} and {high} um')


def point(pair):
    if not isinstance(pair, list) or len(pair) != 2:
        raise ValueError('Use [x, y] pairs in millimetres')
    return tuple(map(microns, pair))


def route_lines(route, seen_pins):
    if not isinstance(route, dict) or ('path_mm' in route) == ('bends_mm' in route):
        raise ValueError('Supply either path_mm with both endpoints or bends_mm with interior points only')
    base = {k: v for k, v in route.items() if k not in ('path_mm', 'bends_mm', 'vias')}
    # Share the exact same net, pad, layer and width restrictions as a straight track.
    header = altium_route.validate_route(base)
    for ref, pad in base['pins']:
        key = (ref.lower(), pad.lower())
        if key in seen_pins:
            raise ValueError('A pad cannot belong to two routes')
        seen_pins.add(key)
    explicit = 'path_mm' in route
    raw = route['path_mm' if explicit else 'bends_mm']
    if not isinstance(raw, list) or not 0 <= len(raw) - (2 if explicit else 0) <= 62:
        raise ValueError('A route needs two endpoints and at most 62 bends')
    points = [point(p) for p in raw]
    if len(set(points)) != len(points):
        raise ValueError('Repeated waypoint')
    if not explicit:
        points = [(0, 0), *points, (0, 0)]  # Replaced by the live pad centres.
    vias = {}
    if not isinstance(route.get('vias', []), list):
        raise ValueError('Supply a list of through-vias')
    for via in route.get('vias', []):
        if not isinstance(via, dict) or set(via) != {'at', 'diameter_mm', 'hole_mm'}:
            raise ValueError('Via requires at, diameter_mm and hole_mm')
        index = via['at']
        if not (isinstance(index, Decimal) and index.is_finite() and 1 <= index < len(points) - 1
                and int(index) == index and index not in vias):
            raise ValueError('Each via must identify a unique interior waypoint, starting at 1')
        diameter, hole = microns(via['diameter_mm'], 100, 3000), microns(via['hole_mm'], 50, 2000)
        if hole >= diameter:
            raise ValueError('Via hole must be smaller than the diameter')
        vias[int(index)] = (diameter, hole)
    yield from (*header, int(explicit), len(points))
    for i, xy in enumerate(points):
        yield from (*xy, *vias.get(i, (0, 0)))


def request(plan, board_name):
    """Serialize one operation type per copy. Keep every plan field out of Pascal code."""
    if not isinstance(plan, dict) or set(plan) not in ({'routes'}, {'moves'}):
        raise ValueError('Supply exactly one of routes or moves')
    kind, items = next(iter(plan.items()))
    if not isinstance(items, list) or not 1 <= len(items) <= 16:
        raise ValueError('Supply 1 to 16 actions per copy')
    lines = ['PE-LAYOUT-1', board_name, kind, len(items)]
    seen, pins = set(), set()
    for item in items:
        if kind == 'moves':
            if not isinstance(item, dict) or set(item) != {'ref', 'from_mm', 'to_mm'}:
                raise ValueError('Move requires ref, from_mm and to_mm')
            name = item['ref']
            if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_+-]{1,64}', name):
                raise ValueError('Use a simple ASCII designator')
            start, end = point(item['from_mm']), point(item['to_mm'])
            if start == end:
                raise ValueError('Expected a change in position')
            lines.extend((name, *start, *end))
        else:
            lines.extend(route_lines(item, pins))
            name = item['net']
        if name.lower() in seen:
            raise ValueError('Each component or net can occur only once')
        seen.add(name.lower())
    return ('\r\n'.join(map(str, lines)) + '\r\n').encode('ascii')


def prepare(board, plan_path, directory):
    return altium_route.stage(board, plan_path, directory, 'Layout', request)


if __name__ == '__main__':
    raise SystemExit(altium_route.cli(__doc__, 'JSON with routes or moves, see references/altium-layout.md', prepare))
