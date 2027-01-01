"""Check a disabled framework-only layer, separately from the full preview."""
from hashlib import sha256
import json
import os

import boundary
from trim import check

TREE = "873bbfe1a7f928e6ee1844ea5ad1e73e5c77add6f533e36e8e5f077d576489d3"
AFTER = "3f705ed4f11ec9e65577346090add24c61af67fe6031f946682d404d53bee888"


class Joint:
    AFTER = AFTER

    def __init__(self, build, *others):
        st = build.lstat()
        check(build.is_dir() and build.resolve(strict=True) == build and
              st.st_uid == os.getuid() and not st.st_mode & 0o077, "expected private build")
        for other in others:
            check(not build.is_relative_to(other) and not other.is_relative_to(build),
                  "overlapping joint inputs")
        self.build = build

    def verify(self, source, original):
        # The preview has already been checked by graph.inputs. Only this
        # separate framework layer will be visible inside the namespace.
        check(not (source / "packages/apps/GmsCompat").exists(), "companion in frozen source")
        files = boundary.preview.tree_entries(self.build / "tree")
        check(len(files) == 169, "unexpected joint inventory")
        h = sha256()
        inventory = {}
        for name, data in sorted(files.items()):
            check(name.startswith("frameworks/base/") and
                  name.endswith((".java", ".aidl", ".kt")), "expected framework sources only")
            path = source / name
            check(path.resolve() == path and (not path.exists() or path.is_file()),
                  "unexpected stock input")
            old = sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            h.update(name.encode() + b"\0" + sha256(data).digest())
            inventory[name] = [old, sha256(data).hexdigest()]
        check(h.hexdigest() == TREE, "wrong framework source selection")
        manifest = (json.dumps(inventory, sort_keys=True, separators=(",", ":")) + "\n").encode()
        actual = sha256(manifest).hexdigest()
        check(actual == AFTER, "unexpected joint inventory " + actual)
        return files, manifest

    def materialize(self, source, original, dest):
        return boundary.write(dest, *self.verify(source, original))
