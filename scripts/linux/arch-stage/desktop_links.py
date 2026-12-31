"""Model relocation of PRoot's hardlink substitutes inside the disposable lab."""
import os
from pathlib import Path

PREFIX = '/data/user/0/app.trierarch/files/rootfs/arch/'


def replacements(root):
    usr = root / 'usr'
    if usr.resolve(strict=True) != usr or not usr.is_dir():
        raise ValueError("Unexpected usr directory")
    links = {}
    for parent, dirs, files in os.walk(usr):
        for name in dirs + files:
            path = Path(parent, name)
            if not path.is_symlink():
                continue
            raw = os.readlink(path)
            if not raw.startswith(PREFIX):
                continue
            relative = Path(raw[len(PREFIX):])
            if ('..' in relative.parts or relative.parts[:1] != ('usr',)
                    or not relative.name.startswith('.l2s.')):
                raise ValueError(path)
            target = root / relative
            if target.parent.resolve(strict=True) != target.parent:
                raise ValueError(target)
            links[path] = target
    for path in links:
        seen = set()
        end = path
        while end in links:
            if end in seen:
                raise ValueError("Cyclic PRoot chain")
            seen.add(end)
            end = links[end]
        if end.is_symlink() or not end.is_file():
            raise ValueError(end)
    return links


def quarantine(root, database, files, backup):
    import hashlib
    owned = set()
    for listing in database.glob('*/files'):
        owned.update(listing.read_text().splitlines())
    matches = []
    for name in files:
        if not name.startswith('usr/') or name.endswith('/'):
            continue
        path = root / name
        if '..' in path.parts or path.is_symlink():
            raise ValueError(name)
        if path.is_file():
            if path.resolve(strict=True) != path or name in owned:
                raise ValueError(name)
            matches.append(name)
    digest = hashlib.sha256('\n'.join(sorted(matches)).encode()).hexdigest()
    if digest != 'e9f0fdba8c59e3f012099594d3d207e0f689c87de1d01f6b81f6f5a378bd3bc3':
        raise ValueError('Unexpected CMake collision set')
    backup.mkdir()
    for name in matches:
        (backup / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).rename(backup / name)
    print('Set aside', len(matches), 'unowned files in tmpfs')


if __name__ == '__main__':
    root = Path('/tmp/root')
    if not Path('/manifest').is_file() or os.getuid() != 0 or not Path('/image').is_dir():
        raise SystemExit("Lab only")
    quarantine(root, Path('/tmp/db/local'), Path('/tmp/cmake.files').read_text().splitlines(),
               Path('/tmp/aside'))
    links = replacements(root)
    for path, target in links.items():
        path.unlink()
        path.symlink_to(os.path.relpath(target, path.parent))
    print('Rebased', len(links), 'links in temporary copy')
    for path in links:
        path.resolve(strict=True)
