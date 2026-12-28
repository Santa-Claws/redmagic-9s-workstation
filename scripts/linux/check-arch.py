"""Check files and link targets inside a fresh extraction, before first launch."""
import hashlib
import json
import os
from pathlib import Path

files, links = json.loads(Path('inventory.json').read_text())
os.chdir('arch')
bad = []
for name, expected in files.items():
    path = Path(name)
    if path.is_symlink() or not path.is_file():
        bad.append(name)
        continue
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != expected:
            bad.append(name)
for name, target in links.items():
    if not os.path.islink(name) or os.readlink(name) != target:
        bad.append(name)
print(len(files), 'files,', len(links), 'symlinks,', len(bad), 'failures')
if bad:
    raise SystemExit(str(bad[:5]))
