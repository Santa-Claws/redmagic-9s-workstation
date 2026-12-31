from pathlib import Path
import tempfile
import unittest

import desktop_cache
from desktop_links import PREFIX, quarantine, replacements


class Desktop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.bin = self.root / "usr/bin"
        self.bin.mkdir(parents=True)
        self.command = self.bin / "gcc"
        self.target = self.bin / ".l2s.gcc"
        self.command.symlink_to(PREFIX + "usr/bin/.l2s.gcc")

    def test_frozen_plan(self):
        with self.assertRaises(ValueError):
            desktop_cache.reviewed(b"")

    def test_chain(self):
        last = self.bin / ".l2s.gcc.0002"
        last.touch()
        self.target.symlink_to(PREFIX + "usr/bin/.l2s.gcc.0002")
        (self.bin / "other").symlink_to("/usr/bin/gcc")
        self.assertEqual(replacements(self.root), {self.command: self.target, self.target: last})

    def test_missing_and_cycle(self):
        with self.assertRaises(ValueError):
            replacements(self.root)
        self.target.symlink_to(PREFIX + "usr/bin/.l2s.gcc")
        with self.assertRaises(ValueError):
            replacements(self.root)

    def test_escape(self):
        self.target.touch()
        (self.bin / "alias").symlink_to("..")
        for dest in ("usr/bin/../bin/.l2s.gcc", "usr/bin/alias/bin/.l2s.gcc",
                     "usr/bin/gcc", "/usr/bin/.l2s.gcc"):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                self.command.unlink()
                self.command.symlink_to(PREFIX + dest)
                replacements(self.root)

    def test_quarantine_refuses_owned_and_unreviewed(self):
        self.target.touch()
        db = self.root / "db"
        (db / "test").mkdir(parents=True)
        listing = db / "test/files"
        relative = 'usr/bin/.l2s.gcc'
        for content in (relative, ""):
            listing.write_text(content)
            with self.assertRaises(ValueError):
                quarantine(self.root, db, [relative], self.root / "backup")
            self.assertTrue(self.target.exists())
            self.assertFalse((self.root / "backup").exists())
