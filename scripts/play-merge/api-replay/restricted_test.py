"""Exercise the restricted overlay, refusal paths and the graph completion binding."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import materialize
import replay
import restricted
from restricted import boundary


class Overlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boundary.preview.verify(source, original)
        cls.parent, cls.old = boundary.verify(source, original)
        cls.files, cls.manifest = restricted.verify(source, original)

    def test_profile(self):
        self.assertEqual(len(self.files), 339)
        self.assertEqual(self.parent.keys() - self.files.keys(), {
            boundary.JAVA + "app/BroadcastOptions.java",
            boundary.JAVA + "app/PendingIntent.java",
            boundary.JAVA + "os/BinderProxy.java",
            "frameworks/base/apex/jobscheduler/framework/java/android/os/PowerExemptionManager.java",
        })
        self.assertEqual(set(self.files) - self.parent.keys(), set())
        edits = {name for name in self.files if self.files[name] != self.parent[name]}
        self.assertEqual(len(edits), 15)
        self.assertTrue(all(p.endswith((".kt", ".java")) for p in edits))

    def test_combination(self):
        names = sorted(self.parent)
        altered = self.parent.copy()
        for name in names[:15]:
            altered[name] = b"unreviewed"
        changed = self.parent.copy()
        for name in names[14:18]:
            changed[name] = b"different"
        with self.assertRaisesRegex(SystemExit, "edit set"):
            restricted.combine(self.parent, altered, changed)
        changed[names[14]] = self.parent[names[14]]
        changed[names[18]] = b"changed"
        with self.assertRaisesRegex(SystemExit, "combined source"):
            restricted.combine(self.parent, altered, changed)
        del changed[names[18]]
        with self.assertRaisesRegex(SystemExit, "file set"):
            restricted.combine(self.parent, altered, changed)

    def test_copy(self):
        with TemporaryDirectory(dir=scratch) as tmp:
            work = Path(tmp)
            dest = work / "narrow"
            materialize.derive(source, original, dest, restricted, False)
            materialize.derive(source, original, dest, restricted, True)
            with self.assertRaises(SystemExit):
                materialize.validate_paths(source, original, dest, False)
            (work / "tmp").mkdir()
            (work / "tmp/graph-completed").write_text("graph completed\n")
            (work / "profile").write_text(restricted.AFTER + "\n")
            replay.check_internal_graph(work, self.files, self.manifest)
            with self.assertRaises(SystemExit):
                replay.check_internal_graph(work, self.parent, self.old)
            (work / "profile").write_text(boundary.AFTER + "\n")
            with self.assertRaises(SystemExit):
                replay.check_internal_graph(work, self.files, self.manifest)
            marker = dest / "inventory.json"
            marker.write_bytes(self.old)
            with self.assertRaises(SystemExit):
                materialize.compare(dest, self.files, self.manifest)
            marker.write_bytes(self.manifest)
            leaf = dest / "tree" / next(iter(self.files))
            leaf.write_bytes(b"untrusted")
            with self.assertRaises(SystemExit):
                materialize.compare(dest, self.files, self.manifest)
            leaf.unlink()
            leaf.symlink_to(marker)
            with self.assertRaises(SystemExit):
                materialize.compare(dest, self.files, self.manifest)

    def test_paths(self):
        with TemporaryDirectory(dir=scratch) as tmp:
            work = Path(tmp)
            (work / "link").symlink_to(work / "unknown")
            for path in [work / "link", source / "unused", original / "unused", work / ".." / "unused"]:
                with self.assertRaises(SystemExit):
                    materialize.validate_paths(source, original, path, False)
            work.chmod(0o750)
            with self.assertRaises(SystemExit):
                materialize.validate_paths(source, original, work / "unused", False)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("Usage: restricted_test.py SOURCE PREVIEW PRIVATE_SCRATCH")
    source, original, scratch = map(replay.graph.path, sys.argv[1:])
    replay.graph.private(scratch)
    unittest.main(argv=sys.argv[:1])
