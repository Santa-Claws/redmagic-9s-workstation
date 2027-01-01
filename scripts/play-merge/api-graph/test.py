"""Integration checks against the pinned pair of offline graphs."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract


class GraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = extract.load(graph, stock, source, preview)
        cls.before = extract.parse(stock, "public", stock=True)
        cls.after = cls.results["public"]

    def test_inventory(self):
        self.assertEqual(tuple(self.results), ("public", "system", "module-lib", "test"))
        for surface in self.results.values():
            self.assertEqual(len(surface.rsp), 5503)
            self.assertEqual(len(surface.aidl_flags), 58)
            self.assertEqual(list(map(len, surface.aidl_groups)), [50] * 46 + [30])
            self.assertEqual(sum("/gen/aidl/aidl" in p for p in surface.generated), 47)
        inputs = set().union(*(s.generated for s in self.results.values()))
        outputs = set().union(*(s.outputs for s in self.results.values()))
        self.assertEqual((len(inputs), len(outputs)), (1279, 35))

    def test_unsafe_paths(self):
        for path in ("/abs", "../escape", "foo//bar", "foo/.", "-o", "a;echo", "a$b", "a b"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                extract.safe(path)

    def test_wrong_graph(self):
        with self.assertRaisesRegex(ValueError, "module block"):
            extract.parse(stock, "public")
        with patch.object(extract, "fragment", return_value=b"changed"):
            with self.assertRaisesRegex(ValueError, "module block"):
                extract.parse(graph, "public")

    def test_mutations(self):
        for field in ("outputs", "aidl_flags", "generated", "rsp", "dependencies", "aidl_groups"):
            changed = replace(self.after, **{field: getattr(self.after, field)[::-1]})
            with self.subTest(field=field), self.assertRaises(ValueError):
                extract.compare("public", self.before, changed, stock, source, preview / "tree")
        with self.assertRaisesRegex(ValueError, "Metalava commands"):
            extract.compare("public", self.before, replace(self.after, manifest=Path(__file__)),
                            stock, source, preview / "tree")

    def test_incomplete_dependencies(self):
        with self.assertRaisesRegex(ValueError, "stock generated"):
            extract.verify_generated(stock, self.after.outputs)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: test.py GRAPH_OUT STOCK_OUT FROZEN PREVIEW")
    graph, stock, source, preview = (Path(s).resolve(strict=True) for s in sys.argv[1:])
    unittest.main(argv=sys.argv[:1])
