#!/usr/bin/env python3
"""Corrupt a temporary clone only. All negative cases must fail before a graph check."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import preview


def reject(func, *args):
    try:
        func(*args)
    except (SystemExit, ValueError):
        return 1
    raise RuntimeError("Mutation was accepted")


def tests(frozen, original):
    preview.verify(frozen, original)
    count = 0
    with TemporaryDirectory() as temp:
        root = copytree(original, Path(temp) / "preview")
        tree = root / "tree"
        bp = tree / preview.modules.APP / "Android.bp"
        manifest = root / "inventory.json"
        real = manifest.read_bytes()
        with redirect_stdout(StringIO()):
            preview.verify(frozen, root)
            for value in (b"", real + b"\n"):
                manifest.write_bytes(value)
                count += reject(preview.verify, frozen, root)
            manifest.write_bytes(real)
            root.chmod(0o755)
            count += reject(preview.verify, frozen, root)
            root.chmod(0o700)
            name = tree / ".wh.frameworks"
            name.touch()
            count += reject(preview.tree_entries, tree)
            name.unlink()
            name = tree / "shadow"
            name.mkdir()
            count += reject(preview.tree_entries, tree)
            name.rmdir()
            for part in ("", "/system", "../data", "x/../y", "x/./y", ".wh.a", "x//y",
                         "a\\b", "src/\na", "src/\ta"):
                count += reject(preview.safe_name, part)
            for create in (lambda: name.symlink_to(bp), lambda: name.hardlink_to(bp),
                           lambda: os.mkfifo(name)):
                create()
                count += reject(preview.tree_entries, tree)
                name.unlink()
            bp.chmod(0o700)
            count += reject(preview.tree_entries, tree)
            bp.chmod(0o600)
            before = bp.read_bytes()
            bp.write_bytes(before.replace(b"enabled: false", b"enabled: true"))
            app = {k: v for k, v in preview.tree_entries(tree).items()
                   if k.startswith((preview.modules.APP, preview.modules.SEARCH))}
            count += reject(preview.modules.validate, app)
            bp.write_bytes(before)
            guard = "frameworks/base/services/core/java/com/android/server/pdb/PersistentDataBlockService.java"
            count += reject(preview.protected_files, frozen, {guard: b"changed"})
            count += reject(preview.protected_files, frozen, {"frameworks/base/core/res/AndroidManifest.xml": b""})
            ui = tree / preview.CONTROLLER
            stock = ui.read_bytes()
            ui.write_bytes(stock.replace(b"GmsCompatLib.isTrusted(mContext)", b"true"))
            count += reject(preview.verify, frozen, root)
            ui.write_bytes(stock)
            preview.verify(frozen, root)
    print(f"Disabled preview verified and {count} unsafe variants rejected")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        sys.exit("Usage: preview-tests.py FROZEN PREVIEW")
    tests(*(Path(p).resolve(strict=True) for p in sys.argv[1:]))
