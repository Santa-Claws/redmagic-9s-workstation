"""Offline synthetic version cases. No catalog or tree required."""
from pathlib import Path
import runpy
import unittest

model = runpy.run_path(str(Path(__file__).with_name('audit.py')))
transition = model['transition']
core, store = model['CAPS']


class VersionRules(unittest.TestCase):
    def test_bounds(self):
        old = (core - 2, store - 2)
        for pair in ((core, store), (core - 1, store - 1),
                     (core, old[1]), (old[0], store)):
            self.assertEqual(transition(old, pair), 'needs independent review')
        for pair in ((core + 1, store), (core, store + 1),
                     model['REVIEWED'], (264032035, 85354840)):
            self.assertEqual(transition(old, pair), 'over cap')

    def test_no_reinstall_or_rollback(self):
        self.assertEqual(transition((4, 5), (4, 5)), 'no update')
        for old, goal in [((4, 5), (3, 6)), ((4, 5), (5, 4)),
                          (model['REVIEWED'], model['CAPS'])]:
            self.assertEqual(transition(old, goal), 'downgrade')

    def test_malformed_and_missing(self):
        for bad in (None, (), (1,), (1, 2, 3), [1, 2], (True, 1), (1, '2'),
                    (1.0, 2), (0, 3), (1, -2), (None, 3), (1, 2**63)):
            for a, b in ((bad, (1, 2)), ((1, 2), bad)):
                self.assertEqual(transition(a, b), 'invalid or missing version')


if __name__ == '__main__':
    unittest.main()
