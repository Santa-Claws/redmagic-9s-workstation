import io
from pathlib import Path
import runpy
import unittest
import zipfile

sign = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/setup/sign-release.py'))


class ReleaseTests(unittest.TestCase):
    def test_reject_old_missing_duplicate_or_unexpected(self):
        for values in [[], ['2025-11-05'], ['2026-12-01'] * 2, ['2027-01-01']]:
            with zipfile.ZipFile(io.BytesIO(), 'w') as z:
                z.writestr('SYSTEM/build.prop', ''.join(
                    f'ro.build.version.security_patch={v}\n' for v in values))
                with self.assertRaises(ValueError):
                    sign['check_patch'](z, '2026-12-01')

    def test_build_identity(self):
        for version in ('15', '16'):
            fp = f'nubia/lineage_tiro/tiro:{version}/BP4A/example:userdebug/release-keys'
            with zipfile.ZipFile(io.BytesIO(), 'w') as z:
                z.writestr('SYSTEM/build.prop', f"""ro.build.version.release=16
ro.build.fingerprint={fp}
ro.system.build.fingerprint={fp}
ro.build.description=lineage_tiro-userdebug 16 BP4A example release-keys
ro.product.system.device=NX769J
ro.product.system.name=NX769J-UN
""")
                if version == '15':
                    with self.assertRaises(ValueError):
                        sign['check_identity'](z)
                else:
                    self.assertEqual(sign['check_identity'](z), fp)

    def test_mappings(self):
        with zipfile.ZipFile(io.BytesIO(), 'w') as z:
            z.writestr('SYSTEM/build.prop', 'ro.build.version.security_patch=2026-12-01\n')
            sign['check_patch'](z, '2026-12-01')
            z.writestr('META/apkcerts.txt', 'certificate="PRESIGNED"\ncertificate="' +
                       sign['TEST'] + '.x509.pem"\n')
            z.writestr('META/apexkeys.txt',
                       'name="a.apex" container_certificate="a.x509.pem" private_key="a.pem"\n'
                       'name="b.apex" container_certificate="PRESIGNED" private_key="PRESIGNED"\n')
            apk, containers, payload = sign['mappings'](z, Path('keys'))
            self.assertEqual(apk[sign['TEST']], Path('keys/releasekey'))
            self.assertEqual(containers, {'a.apex': 'a'})
            self.assertEqual(set(payload), {'a.apex'})
            self.assertNotIn('PRESIGNED', apk)
            self.assertNotEqual(apk['a'], payload['a.apex'])
