"""Regression checks for verify_apk.py on synthetic input. No signing or APKs required."""
import unittest

import verify_apk as v

MANIFEST = ('package="com.android.settings"\nsharedUserId(0x0101000b)="android.uid.system"\n'
            'versionCode(0x0101021b)=36\nversionName(0x0101021c)="16"\n')
VPN = '"tiro_vpn_settings"'
NUBIA = '"tiro_nubia_fan"\n"tiro_nubia_triggers"'
BASE = ('        E: Preference\n'
        '          A: http://schemas.android.com/apk/res/android:key(0x010101e8)="permission_settings"\n')
ROWS = "".join(f'''        E: Preference
          A: http://schemas.android.com/apk/res/android:title(0x010101e1)=@string/{k}
          A: http://schemas.android.com/apk/res/android:key(0x010101e8)="{k}" (Raw: "{k}")
          A: http://schemas.android.com/apk/res-auto:isPreferenceVisible(attr/isPreferenceVisible)=false
          A: http://schemas.android.com/apk/res-auto:searchable(attr/searchable)=false
''' for k in v.KEYS)
NAMES = {"string/" + node.attrib["name"] for node in v.ET.parse(v.HERE / "tiro_owner_privacy.xml").getroot()}


class VerifyTest(unittest.TestCase):
    def test_resource_renumbering(self):
        self.assertEqual(v.normalize('label=@0x7f001234 (line=42)\n', {"0x7f001234": "string/name"}),
                         "label=@string/name\n")
        with self.assertRaises(KeyError):
            v.normalize("label=@0x7f123456", {})

    def test_trees(self):
        old = set(), (MANIFEST, BASE, VPN, NUBIA)
        candidate = [MANIFEST, BASE + ROWS, VPN, NUBIA]
        v.compare_tables(old, (NAMES, candidate))
        for index, changed in (
                (0, MANIFEST + "android.permission.CAMERA"),
                (1, ROWS + BASE), (1, BASE + ROWS * 2),
                (1, BASE + ROWS.replace("=false", "=true")),
                (1, BASE + ROWS.replace("tiro_owner_media", "other")),
                (1, BASE + ROWS.rsplit("        E: Preference", 1)[0]),
                (1, BASE + ROWS.replace("tiro_owner_all_files", "tiro_owner_contacts")),
                (2, ""), (3, NUBIA + "extra")):
            bad = candidate.copy()
            bad[index] = changed
            with self.subTest(index=index, changed=changed), self.assertRaises(ValueError):
                v.compare_tables(old, (NAMES, bad))
        with self.assertRaises(ValueError):
            v.compare_tables(old, (NAMES | {"string/extra"}, candidate))

    def test_previous_owner(self):
        trees = (MANIFEST, BASE + ROWS, VPN, NUBIA)
        previous = (NAMES - v.GUIDANCE, trees)
        v.compare_tables(previous, (NAMES, trees), previous_owner=True)
        for bad in (previous, (NAMES | {"extra"}, trees), (NAMES, (MANIFEST, BASE, VPN, NUBIA)),
                    *((NAMES - {name}, trees) for name in v.GUIDANCE)):
            with self.assertRaises(ValueError):
                v.compare_tables(previous, bad, previous_owner=True)
        with self.assertRaises(ValueError):
            v.compare_tables(previous, (NAMES, trees))
        archive = ({v.APP_CONTEXT} | v.ADDITIONS, v.ADDITIONS, set())
        v.compare_archives(archive, archive, previous_owner=True)
        for bad in ((archive[0] | {b"other"}, v.ADDITIONS, set()),
                    (archive[0], v.ADDITIONS | {b"other"}, set()), (*archive[:2], {"extra"})):
            with self.assertRaises(ValueError):
                v.compare_archives(archive, bad, previous_owner=True)

    def test_dex(self):
        old = {v.APP_CONTEXT}, set(), set()
        for candidate in (({v.APP_CONTEXT}, set(), set()),
                          ({v.APP_CONTEXT, b"Lnew/reference;"}, v.ADDITIONS, set()),
                          ({v.APP_CONTEXT}, v.ADDITIONS | {b"Lnew/code;"}, set()),
                          ({v.APP_CONTEXT}, v.ADDITIONS, {"extra"})):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                v.compare_archives(old, candidate)
        with self.assertRaises(ValueError):
            v.dex_types(b"dex\n039\0" + b"\0" * 104)


if __name__ == "__main__":
    unittest.main()
