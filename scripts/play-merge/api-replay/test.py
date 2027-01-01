"""Test the real source boundary and report comparator without running Android tools."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay
from replay import boundary


class Reports(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.stock, self.layer = root / "frozen", root / "candidate"
        self.file = "frameworks/base/core/java/android/Example.java"
        self.src = b"class X {\n    /** comment */\n    void f() {}\n    int y;\n}\n"
        for d, content in [(self.stock, self.src), (self.layer, b"// header\n" + self.src)]:
            f = d / self.file
            f.parent.mkdir(parents=True)
            f.write_bytes(content)
        self.before = (self.file + ":3: warning: check [Example]\n").encode()
        self.after = self.before.replace(b":3:", b":4:")

    def moves(self, old, new):
        return replay.moved_diagnostics(old, new, self.stock, self.layer)

    def test_shift(self):
        for severity in (b"warning", b"error"):
            a = self.before.replace(b"warning", severity)
            b = self.after.replace(b"warning", severity)
            self.assertEqual(self.moves(a, b), 1)
            self.assertIsNone(replay.moved_diagnostics(a, b, self.stock, None))

    def test_unrelated(self):
        for other in (b"", self.after * 2, self.after[:-1],
                      self.after.replace(b"warning", b"error"),
                      self.after.replace(b"check", b"new check"),
                      self.after.replace(b":4:", b":2:"),
                      self.after.replace(b":4:", b":300:"),
                      self.after.replace(b"/android/", b"/other/")):
            self.assertIsNone(self.moves(self.before, other))
        self.assertIsNone(self.moves(self.before + self.after, self.after + self.before))
        for bad in (b"/../", b"//", b"/./"):
            self.assertIsNone(self.moves(*(x.replace(b"/android/", bad) for x in [self.before, self.after])))

    def test_changed_context(self):
        f = self.layer / self.file
        f.write_bytes(f.read_bytes().replace(b"void f()", b"void g()"))
        self.assertIsNone(self.moves(self.before, self.after))
        f.write_bytes(b"// header\n" + self.src.replace(b"comment", b"new").replace(b"int y", b"long z"))
        self.assertIsNone(self.moves(self.before, self.after))
        f.unlink()
        f.symlink_to(self.stock / self.file)
        self.assertIsNone(self.moves(self.before, self.after))

    def test_normalization(self):
        raw = b"Existing: /src/out/soong/.temp/sbox/" + b"e"*40 + b"/foo\n"
        for name, prefix in [("a.txt", b"/src/out"), ("a_baseline.txt", b"/other/out")]:
            self.assertEqual(replay.normalized(Path(name), raw, prefix), raw)
        self.assertEqual(replay.normalized(Path("a_baseline.txt"), raw, b"/src/out"),
                         raw.replace(b"/src/out", b"<workspace>/out"))


class RealSource(unittest.TestCase):
    def test_files(self):
        original = boundary.preview.tree_entries(preview / "tree")
        files, inventory = boundary.verify(source, preview)
        self.assertEqual((len(original), len(files)), (363, 343))
        self.assertEqual(len(json.loads(inventory)["entries"]), 343)
        removed = set(original) - set(files)
        self.assertEqual(sum(n.startswith(boundary.MODULES) for n in removed), 17)
        self.assertIn(boundary.JAVA + "content/Context.java", removed)
        for kind in ("system", "module-lib"):
            self.assertIn(boundary.BASE + "api/" + kind + "-current.txt", removed)
        added_types = modified_methods = 0
        for name, raw in files.items():
            if not name.endswith(".java"):
                continue
            count = original[name].count(b"@SystemApi") - raw.count(b"@SystemApi")
            if (source / name).exists():
                modified_methods += count
                self.assertGreaterEqual(raw.count(b"@SystemApi"), (source / name).read_bytes().count(b"@SystemApi"))
            elif count:
                self.assertEqual(count, 1)
                self.assertIn(b"@hide", raw)
                added_types += 1
        self.assertEqual((added_types, modified_methods), (26, 4))
        pm = files[boundary.JAVA + "app/ApplicationPackageManager.java"]
        self.assertRegex(pm, rb"@UnsupportedAppUsage\s+protected ApplicationPackageManager\(ContextImpl ")
        self.assertEqual(pm.count(b"protected ApplicationPackageManager(Context "), 1)
        self.assertNotRegex(pm, rb"@UnsupportedAppUsage\s+public \w+ (?:findPackage|updateListOfBusyPackages)\(")
        for snapshot in (files, {**original, "added": b"no"}, {**original, next(iter(original)): b""}):
            with self.assertRaises(SystemExit):
                boundary.transform(source, snapshot)

    def test_graph_profile(self):
        files, inventory = boundary.verify(source, preview)
        with TemporaryDirectory(dir=scratch) as d:
            parent = Path(d)
            tree = boundary.materialize(source, preview, parent / "narrow")
            (parent / "tmp").mkdir()
            (parent / "tmp/graph-completed").write_text("graph completed\n")
            marker = parent / "profile"
            marker.write_text(boundary.AFTER + "\n")
            replay.check_internal_graph(parent, files, inventory)
            marker.write_text(boundary.preview.EXPECTED + "\n")
            with self.assertRaises(SystemExit):
                replay.check_internal_graph(parent, files, inventory)
            marker.write_text(boundary.AFTER + "\n")
            (tree / next(iter(files))).write_bytes(b"changed")
            with self.assertRaises(SystemExit):
                replay.check_internal_graph(parent, files, inventory)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: test.py SOURCE PREVIEW PRIVATE_MANIFEST PRIVATE_SCRATCH")
    source, preview, xml, scratch = map(replay.graph.path, sys.argv[1:])
    replay.graph.inputs(source, preview, xml, scratch)
    unittest.main(argv=sys.argv[:1])
