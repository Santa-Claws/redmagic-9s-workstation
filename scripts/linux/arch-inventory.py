"""Build an offline checksum manifest and a hard-link replacement tar for Android."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile

archive, output = map(Path, sys.argv[1:])
expected = '42a4eeaa038994ffd31fa173256ef2f0ef511358eeb41b9ea1f8626391b9b319'
with archive.open('rb') as f:
    if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
        sys.exit('Wrong archive for the verified 2026-08-05 release')
files = {}
links = {}
symlinks = {}
with tarfile.open(archive, 'r|gz') as src:
    for m in src:
        if '..' in Path(m.name).parts or m.name.startswith('/') or '\n' in m.name:
            sys.exit('Unsafe archive path')
        if m.name.startswith('./dev/'):
            continue
        if m.isfile():
            files[m.name] = hashlib.file_digest(src.extractfile(m), 'sha256').hexdigest()
        elif m.islnk():
            links[m.name] = m.linkname
        elif m.issym():
            symlinks[m.name] = m.linkname
        elif not m.isdir():
            sys.exit('Unexpected file type')
print(len(files), 'regular,', len(links), 'hard links,', len(symlinks), 'symlinks')
by_source = {}
for name, target in links.items():
    files[name] = files[target]
    by_source.setdefault(target, []).append(name)
with tarfile.open(archive, 'r|gz') as src, tarfile.open(output/'copies.tgz','w:gz') as dest:
    for m in src:
        if m.name in by_source:
            data = src.extractfile(m).read()
            for name in by_source[m.name]:
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(data), m.mode & 0o777, m.mtime
                dest.addfile(info, io.BytesIO(data))
(output/'inventory.json').write_text(json.dumps([files, symlinks]))
