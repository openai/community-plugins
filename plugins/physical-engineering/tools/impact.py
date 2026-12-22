#!/usr/bin/env python3
"""Trace changes through recorded exports and analyses without running project code."""
from __future__ import annotations

import argparse
from collections import defaultdict, deque
import json
from pathlib import Path, PureWindowsPath
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from engineering import Refused, relative
from exchange import IDENTIFIER, RECORDS, file_hash, unique_keys, validate


def read_records(root):
    directory = relative(root, RECORDS)
    if not directory.is_dir():
        raise Refused(f'Expected exchange records in {RECORDS}')
    records = {}
    for entry in sorted(directory.iterdir()):
        path = relative(root, entry.relative_to(root).as_posix())
        if path.name == '.DS_Store' and path.is_file():
            continue
        if not path.is_file() or path.suffix != '.json' or not IDENTIFIER.fullmatch(path.stem):
            raise Refused(f'Unexpected entry in {RECORDS}: {path.name}')
        try:
            record = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
            validate(record)
            if record['inputs'].keys() & record['outputs'].keys():
                raise Refused('The same file cannot be both an input and an output')
            records[path.stem] = record
        except ValueError as exc:
            raise Refused(f'{path.name}: {exc}') from exc
    if not records:
        raise Refused(f'No exchange records in {RECORDS}')
    return records


def current_hash(root, name, seen):
    # A missing file is reviewable only after validating its path.
    path = relative(root, name)
    if (path.relative_to(root).as_posix() != name or PureWindowsPath(name).drive
            or name.casefold().startswith(RECORDS + '/')):
        raise Refused(f'Expected a project file outside {RECORDS}: {name}')
    try:
        path.stat()
    except FileNotFoundError:
        return None
    return file_hash(root, name, seen)


def cycles(edges):
    """Report a witness for each back edge. Long chains need no Python recursion."""
    done = set()
    for start in edges:
        if start in done:
            continue
        active = {start: 0}
        stack = [(start, iter(edges[start]))]
        while stack:
            node, children = stack[-1]
            edge = next(children, None)
            if edge is None:
                stack.pop()
                del active[node]
                done.add(node)
                continue
            child, name = edge
            if child in active:
                yield name, list(active)[active[child]:] + [child]
            elif child not in done:
                active[child] = len(stack)
                stack.append((child, iter(edges[child])))


def impact(project, changed):
    if project.is_symlink():
        raise Refused('Project directory may not be a symlink')
    root = project.resolve(strict=True)
    records = read_records(root)

    # Match the version a consumer actually used, even after later re-exports.
    producers = defaultdict(list)
    files = set()
    for rid, record in records.items():
        files.update(record['inputs'])
        files.update(record['outputs'])
        for version in record['outputs'].items():
            producers[version].append(rid)
    edges = {rid: [] for rid in records}
    for rid, record in records.items():
        for version in sorted(record['inputs'].items()):
            for producer in producers.get(version, ()):
                edges[producer].append((rid, version[0]))

    # Hash once per path. Reject hard-linked aliases even across separate records.
    seen = set()
    current = {name: current_hash(root, name, seen) for name in sorted(files | changed)}
    seeds = defaultdict(set)
    for rid, record in records.items():
        for role in ('inputs', 'outputs'):
            for name, expected in record[role].items():
                if current[name] != expected:
                    kind = 'missing' if current[name] is None else 'changed'
                    seeds[kind, name].add(rid)
                if name in changed:
                    seeds['selected', name].add(rid)

    ambiguities = []
    for (name, digest), ids in sorted(producers.items()):
        if len(ids) > 1:
            ambiguities.append({'kind': 'multiple_producers', 'file': name,
                                'sha256': digest, 'records': ids})
            seeds['ambiguous', name].update(ids)
    for name, chain in cycles(edges):
        ambiguities.append({'kind': 'cycle', 'chain': chain})
        seeds['cycle', name].add(chain[0])

    # Keep one shortest explanation per cause, even when multiple paths converge.
    reasons = defaultdict(list)
    for (kind, name), starts in sorted(seeds.items()):
        queue = deque()
        visited = set(starts)
        for rid in sorted(starts):
            reasons[rid].append({'kind': kind, 'file': name, 'chain': [rid]})
            queue.append([rid])
        while queue:
            chain = queue.popleft()
            for child, via in edges[chain[-1]]:
                if child not in visited:
                    visited.add(child)
                    route = chain + [child]
                    reasons[child].append({'kind': 'upstream', 'cause': kind, 'file': name,
                                           'via': via, 'chain': route})
                    queue.append(route)

    affected = [{'id': rid, 'outputs': sorted(records[rid]['outputs']), 'reasons': reasons[rid]}
                for rid in sorted(reasons)]
    unrecorded = sorted(changed - files)
    return {'status': 'review_needed' if affected or unrecorded else 'no_recorded_impact',
            'affected': affected, 'ambiguities': ambiguities, 'unrecorded': unrecorded,
            'no_recorded_impact': sorted(records.keys() - reasons.keys())}


class ImpactParser(argparse.ArgumentParser):
    def error(self, message):
        # Reserve exit 2 for a successful analysis that found work to review.
        raise Refused(message)


def main():
    parser = ImpactParser(description=__doc__,
        epilog='Exit 0 for no recorded impact, 2 for review, 1 for invalid data.')
    parser.add_argument('project', type=Path)
    parser.add_argument('--changed', action='append', default=[], metavar='FILE',
                        help='Also plan a change to this project-relative file (repeatable)')
    try:
        args = parser.parse_args()
        result = impact(args.project, set(args.changed))
    except (ValueError, OSError, RecursionError) as exc:
        print(json.dumps({'status': 'error', 'reason': str(exc)}))
        return 1
    print(json.dumps(result, indent=2))
    return 2 if result['status'] == 'review_needed' else 0


if __name__ == '__main__':
    sys.exit(main())
