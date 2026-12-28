"""Negative checks for the read-only boot image inspector."""
import runpy
from pathlib import Path
import struct
import unittest

ramdisk = runpy.run_path(str(Path(__file__).resolve().parents[1] /
    'scripts/diagnostics/inspect-init-boot.py'))['ramdisk']


class HeaderTest(unittest.TestCase):
    def setUp(self):
        self.img = bytearray(4096 + 8)
        struct.pack_into('<8s4I', self.img, 0, b'ANDROID!', 0, 8, 0, 1584)
        struct.pack_into('<I', self.img, 40, 4)

    def test_invalid_headers(self):
        for offset, value in [(0, 0), (8, 1), (12, 9), (12, 0), (20, 1580), (40, 3)]:
            with self.subTest(offset=offset):
                buf = self.img.copy()
                struct.pack_into('<I', buf, offset, value)
                with self.assertRaises(ValueError):
                    ramdisk(buf)

    def test_unknown_compression(self):
        with self.assertRaisesRegex(ValueError, 'LZ4'):
            ramdisk(self.img)


if __name__ == '__main__':
    unittest.main()
