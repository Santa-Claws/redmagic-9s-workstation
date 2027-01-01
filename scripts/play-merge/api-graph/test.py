"""Integration checks against the pinned pair of offline graphs."""
from argparse import ArgumentParser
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
        cls.results = extract.load(graph, stock, source, preview, standalone=standalone)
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
                extract.parse(graph, "public", standalone=standalone)

    def test_distinct_graphs(self):
        with self.assertRaisesRegex(ValueError, "conflicting graph profiles"):
            extract.parse(stock, "public", stock=True, standalone=True)
        for surface in self.results:
            with self.subTest(surface=surface), self.assertRaisesRegex(ValueError, "module block"):
                extract.parse(graph, surface, standalone=not standalone)

    def test_mutations(self):
        for field in ("outputs", "aidl_flags", "generated", "rsp", "dependencies", "aidl_groups"):
            changed = replace(self.after, **{field: getattr(self.after, field)[::-1]})
            with self.subTest(field=field), self.assertRaises(ValueError):
                extract.compare("public", self.before, changed, stock, source, tree, standalone=standalone)
        with self.assertRaisesRegex(ValueError, "Metalava commands"):
            extract.compare("public", self.before, replace(self.after, manifest=Path(__file__)),
                            stock, source, tree, standalone=standalone)

    def test_incomplete_dependencies(self):
        with self.assertRaisesRegex(ValueError, "stock generated"):
            extract.verify_generated(stock, self.after.outputs)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    for name in ("graph", "stock", "source", "preview"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--standalone", action="store_true")
    args = parser.parse_args()
    standalone = args.standalone
    graph, stock, source, preview = (p.resolve(strict=True) for p in
                                     (args.graph, args.stock, args.source, args.preview))
    tree = graph.parent / "narrow/tree" if standalone else preview / "tree"
    unittest.main(argv=sys.argv[:1])
