#!/usr/bin/env python3
"""Record which local files went into an export or analysis and detect later edits."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True

from engineering import Refused, digest, relative


RECORDS = 'inputs/records'
IDENTIFIER = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')


def file_hash(root, name, seen):
    path = relative(root, name)
    if (path.relative_to(root).as_posix() != name
            or name.casefold().startswith(RECORDS + '/')
            or not path.is_file()):
        raise Refused(f'Expected a regular project file outside {RECORDS}: {name}')
    # A path alias on a case-insensitive volume can disappear after transfer.
    for parent in path.parents:
        child = path.relative_to(parent).parts[0]
        if not any(item.name == child for item in parent.iterdir()):
            raise Refused(f'Use the file name as stored on disk: {name}')
        if parent == root:
            break
    info = path.stat()
    identity = info.st_dev, info.st_ino
    if identity in seen:
        raise Refused(f'Duplicate file in exchange record: {name}')
    seen.add(identity)
    return digest(path)


def validate(record):
    if (not isinstance(record, dict) or set(record) != {'schema', 'source', 'inputs', 'outputs'}
            or type(record['schema']) is not int or record['schema'] != 1
            or not isinstance(record['source'], str) or not record['source'].strip()):
        raise Refused('Expected a schema 1 record with a source, inputs and outputs')
    for key in ('inputs', 'outputs'):
        files = record[key]
        if (not isinstance(files, dict) or not files
                or any(not isinstance(value, str) or not re.fullmatch('[a-f0-9]{64}', value)
                       for value in files.values())):
            raise Refused(f'Expected nonempty {key} with SHA-256 digests')


def record_files(root, name, source, inputs, outputs):
    root = root.resolve(strict=True)
    if not IDENTIFIER.fullmatch(name):
        raise Refused('Use a lowercase record ID such as lid-rev-b')
    path = relative(root, f'{RECORDS}/{name}.json')
    record = {'schema': 1, 'source': source.strip()}
    seen = set()
    for key, files in [('inputs', inputs), ('outputs', outputs)]:
        record[key] = {item: file_hash(root, item, seen) for item in files}
    validate(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Never refresh an old result just because the inputs changed.
    try:
        with path.open('x', encoding='utf-8') as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write('\n')
    except FileExistsError as exc:
        raise Refused(f'Record {name} already exists. Use a new ID for a new revision.') from exc
    return {'status': 'recorded', 'record': path.relative_to(root).as_posix(), **record}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Refused('Duplicate JSON key')
    return result


def check_records(root):
    """Check user-declared file relationships, including those in copied recipes."""
    root = root.resolve(strict=True)
    directory = relative(root, RECORDS)
    if not directory.exists():
        return []
    if not directory.is_dir():
        raise Refused(f'Expected directory {RECORDS}')
    checked = []
    problems = []
    for entry in sorted(directory.iterdir()):
        if entry.name == '.DS_Store' and entry.is_file() and not entry.is_symlink():
            continue
        path = relative(root, entry.relative_to(root).as_posix())
        if not path.is_file() or path.suffix != '.json' or not IDENTIFIER.fullmatch(path.stem):
            raise Refused(f'Unexpected entry in {RECORDS}: {path.name}')
        try:
            record = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
            validate(record)
            seen = set()
            affected = ', '.join(sorted(record['outputs']))
            for key in ('inputs', 'outputs'):
                for name, expected in record[key].items():
                    try:
                        if file_hash(root, name, seen) != expected:
                            raise Refused(f'changed {key[:-1]} {name}')
                    except (ValueError, OSError) as exc:
                        problems.append(f'{path.stem}: {exc} (review {affected})')
            checked.append({'id': path.stem, 'source': record['source'],
                            'outputs': sorted(record['outputs'])})
        except (ValueError, OSError) as exc:
            problems.append(f'{path.name}: {exc}')
    if problems:
        raise Refused('Review affected exports or analyses. ' + ' | '.join(problems))
    if not checked:
        raise Refused(f'No exchange records in {RECORDS}')
    return checked


def main():
    parser = argparse.ArgumentParser(description=__doc__,
        epilog='Checks compare selected files by SHA-256. No editor, solver or script is run.')
    commands = parser.add_subparsers(dest='command', required=True)
    record = commands.add_parser('record', help='Record an input/output relationship after producing the result')
    record.add_argument('project', type=Path)
    record.add_argument('id', help='New lowercase ID, e.g. enclosure-rev-b')
    record.add_argument('--source', required=True, help='Tool, revision, configuration or command used')
    for role in ('input', 'output'):
        record.add_argument('--' + role, action='append', required=True, metavar='FILE',
                            help=f'Project-relative {role} file (repeat for each file)')
    check = commands.add_parser('check', help='Check all recorded input and output hashes in a project')
    check.add_argument('project', type=Path)
    args = parser.parse_args()
    try:
        if args.command == 'record':
            result = record_files(args.project, args.id, args.source, args.input, args.output)
        else:
            checked = check_records(args.project)
            if not checked:
                raise Refused(f'No exchange records in {RECORDS}')
            result = {'status': 'files_match', 'records': checked}
    except (OSError, ValueError) as exc:
        print(json.dumps({'status': 'error', 'reason': str(exc)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
