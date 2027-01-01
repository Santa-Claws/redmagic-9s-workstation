"""Run with python3 -IB test.py CATALOG."""
from pathlib import Path
import runpy
import sys
import unittest

a = runpy.run_path(str(Path(__file__).with_name('audit.py')))
rpc, services = a['RPC'], a['SERVICES']
process, compare = a['process'], a['compare']


class Generation(unittest.TestCase):
    def test_signed_selection(self):
        self.assertEqual(a['selection'](gradle, signed),
                         {1009: (263234035, 85312740), 1011: (264032035, 85354840)})

    def test_integrity(self):
        with self.assertRaises(a['INDEX']['InvalidSignature']):
            a['selection'](gradle, signed.replace(b'264032035', b'264032034', 1))
        with self.assertRaises(ValueError):
            a['selection'](gradle + b' ', signed)
        with self.assertRaises(ValueError):
            a['check_sources'](services, b'', b'', b'')

    def test_boundary(self):
        for version in (263330999, 263331000, 263331001):
            self.assertEqual(process(version), 'com.google.android.gms' +
                             ('.persistent' if version == 263330999 else ''))
            self.assertEqual(compare(version, 1011, services), ())
            self.assertEqual(compare(version, 1009, rpc),
                             () if version == 263330999 else ('process mismatch',))

    def test_crossed(self):
        self.assertEqual(compare(263234035, 1009, services), ('binding mismatch',))
        self.assertEqual(compare(264032035, 1011, rpc), ('binding mismatch', 'process mismatch'))
        self.assertEqual(compare(263234035, 1011, rpc), ('binding mismatch',))

    def test_unknown(self):
        for invalid in (0, -1, 2**63, True, '263331000', None):
            with self.assertRaises(ValueError):
                process(invalid)
        for companion in (1010, 1012, 1009.0, None):
            with self.assertRaises(ValueError):
                compare(263234035, companion, rpc)
        with self.assertRaises(ValueError):
            compare(263234035, 1009, 'unknown')


if __name__ == '__main__':
    root = Path(sys.argv.pop(1))
    gradle = a['read'](root / 'build.gradle.kts', 128 * 1024)
    signed = a['read'](root / 'metadata.1.0.sjson', 4 * 1024**2)
    unittest.main()
