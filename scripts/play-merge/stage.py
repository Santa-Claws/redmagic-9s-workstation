#!/usr/bin/env python3
"""Compare pinned halogenOS Android 16 QPR2 changes against a frozen ROM tree."""
import argparse
from adapt import adapt, PINS
import collections
import os
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


def git(repo, *args):
    return subprocess.check_output(['git', '-C', repo, *args])


def check_path(name):
    if not re.fullmatch(r'[A-Za-z0-9_./+-]+', name) or name.startswith('/') or any(
            s in ('', '.', '..', '.git') for s in name.split('/')):
        raise ValueError('Unsafe path')


def merge(ours, base, theirs):
    if ours == theirs or base == theirs:
        return 'unchanged', None
    if base == ours:
        return 'clean', theirs
    if None in (ours, base, theirs):
        return 'structural', None
    with tempfile.TemporaryDirectory() as tmp:
        for label, content in zip(('Lineage', 'base', 'donor'), (ours, base, theirs)):
            (Path(tmp)/label).write_bytes(content)
        proc = subprocess.run(['git', 'merge-file', '-p', '--diff3', 'Lineage', 'base', 'donor'],
                              cwd=tmp, stdout=subprocess.PIPE)
        if not 0 <= proc.returncode <= 127:
            proc.check_returncode()
        return ('conflict' if proc.returncode else 'merged'), proc.stdout


def blob(repo, obj):
    if obj == '0'*40:
        return None
    data = git(repo, 'cat-file', 'blob', obj)
    if git_hash(data) != obj or b'\0' in data:
        raise ValueError('Unexpected donor blob')
    return data


def git_hash(data):
    return subprocess.check_output(['git', 'hash-object', '--stdin'], input=data).decode().strip()


def run(a):
    pins = Path(__file__).with_name('revisions.tsv').read_text().splitlines()
    manifest = {e.get('path'):e.get('revision') for e in ET.parse(a.manifest).iter('project')}
    roots = []
    for line in pins:
        path, lineage, base, head = line.split('\t')
        check_path(path)
        if not all(re.fullmatch('[0-9a-f]{40}', x) for x in (lineage, base, head)):
            raise ValueError('Invalid pin')
        if manifest.get(path) != lineage or not (a.source/path).is_dir():
            raise ValueError('Wrong source revision or missing project ' + path)
        roots.append((path, base, head))
    a.dest.mkdir(mode=0o700)
    counts = collections.Counter()
    with (a.dest/'report.tsv').open('x') as report:
        for path, base, head in roots:
            name = 'android_' + path.replace('/', '_')
            repo = a.cache/name
            if a.fetch and not repo.exists():
                repo.mkdir(parents=True)
                git(repo, 'init', '-q')
                git(repo, 'remote', 'add', 'origin', 'https://github.com/halogenOS/'+name+'.git')
                git(repo, 'config', 'remote.origin.promisor', 'true')
                git(repo, 'config', 'remote.origin.partialclonefilter', 'blob:none')
                git(repo, 'fetch', '-q', '--no-tags', '--depth=1', '--filter=blob:none',
                    'origin', base, head)
            diff = git(repo, 'diff', '--no-ext-diff', '--no-textconv', '--raw', '--no-abbrev', '--no-renames', base, head)
            # Batch missing objects in partial clones. Never materialize donor keys.
            git(repo, 'diff', '--no-ext-diff', '--no-textconv', '--no-renames', base, head,
                '--', '.', ':(exclude)*.pem', ':(exclude)*.pk8')
            for row in diff.decode().splitlines():
                meta, file = row.split('\t')
                check_path(file)
                oldmode, newmode, old, new, status = meta[1:].split()
                rel = Path(path)/file
                src = a.source/rel
                content = None
                if file.endswith(('.pem', '.pk8', '.key', '.p12', '.jks')):
                    result = 'key-excluded'
                elif newmode != '100644' or oldmode not in ('000000', '100644'):
                    result = 'mode-review'
                elif src.resolve() != src or (src.exists() and not src.is_file()):
                    result = 'path-review'
                else:
                    ours = src.read_bytes() if src.exists() else None
                    result, content = merge(ours, blob(repo, old), blob(repo, new))
                if rel.name in PINS and content is not None:
                    result, content = adapt(rel.name, content)
                if content is not None:
                    folder = 'conflicts' if result == 'conflict' else 'review'
                    if folder == 'review' and (path in ('art', 'system/sepolicy', 'tools/metalava')
                                               or file == 'packages/Shell/AndroidManifest.xml'):
                        folder = 'held'
                        result = 'held'
                    target = a.dest/folder/rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('xb') as f:
                        f.write(content)
                counts[result] += 1
                print(result, rel, sep='\t', file=report)
    print(dict(counts))
    return 1 if counts.keys() - {'clean', 'merged', 'unchanged'} else 0


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'manifest', 'cache', 'dest'):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    parser.add_argument('--fetch', action='store_true', help='create missing donor repositories')
    raise SystemExit(run(parser.parse_args()))
