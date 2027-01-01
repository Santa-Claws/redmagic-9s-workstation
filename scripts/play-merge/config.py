"""Check pinned data payloads and model the two code-free package layouts."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

aapt, android, fw, gms, app = map(Path, sys.argv[1:])
attr = '{http://schemas.android.com/apk/res/android}'


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def package(folder, payload, name, version, minimum, digest):
    data = payload.read_bytes()
    check(sha256(data).hexdigest() == digest, f'{name} payload drift')
    gradle = (folder / 'build.gradle.kts').read_text()
    for key, value in [('namespace', f'"{name}"'), ('versionCode', version),
                       ('minSdk', minimum), ('targetSdk', 37)]:
        check(gradle.count(f'        {key} = {value}\n' if key != 'namespace'
                           else f'    {key} = {value}\n') == 1, key)
    manifest = ET.parse(folder / 'AndroidManifest.xml')
    root = manifest.getroot()
    check([e.tag for e in root] == ['application'] and len(root[0]) == 0
          and root[0].attrib == {attr+'hasCode': 'false', attr+'label': '@string/app_name'},
          'Unexpected manifest declarations')
    root.set('package', name)
    manifest.write('AndroidManifest.xml', encoding='utf-8')
    subprocess.run([aapt, 'compile', '--dir', folder / 'res', '-o', 'res.zip'], check=True)
    fixture = Path(name + '.zip')
    subprocess.run([aapt, 'link', '-I', android, '--manifest', 'AndroidManifest.xml',
                    '--min-sdk-version', str(minimum), '--target-sdk-version', '37',
                    '--version-code', str(version), '--version-name', str(version),
                    '-o', fixture, 'res.zip'], check=True)
    with zipfile.ZipFile(fixture, 'a') as z:
        z.writestr(payload.name, data)
    with zipfile.ZipFile(fixture) as z:
        check(sorted(z.namelist()) == sorted(['AndroidManifest.xml', 'resources.arsc', payload.name])
              and z.read(payload.name) == data and z.testzip() is None, 'Bad fixture')
    meta = subprocess.check_output([aapt, 'dump', 'badging', fixture], text=True)
    for field in (f"name='{name}' versionCode='{version}' versionName='{version}'",
                  f"minSdkVersion:'{minimum}'", "targetSdkVersion:'37'"):
        check(field in meta, field)
    print(f'{name} v{version} unsigned layout verified')


package(gms/'config-holder/app', gms/'gmscompat_config', 'app.grapheneos.gmscompat.config',
        170, 32, 'e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244')
package(app/'app', app/'app_compat_configs.pb', 'app.grapheneos.AppCompatConfig',
        6, 34, '704a82767909217dd4e12c4955be40d8f540488dfb56151c13f19815890649ba')
names = re.findall(r'pkg_name: "([^"]+)"', Path('decoded').read_text())
check(len(names) == 19 and names == sorted(set(names)) and
      {'com.android.vending', 'com.google.android.gms'} <= set(names), 'Package set')
reader = (fw/'services/core/java/com/android/server/ext/AppCompatConf.java').read_text()
check('"app.grapheneos.AppCompatConfig"' in reader and 'getEntry("app_compat_configs.pb")' in reader
      and '":app_compat_config_proto-src"' in (fw/'proto/Android.bp').read_text(),
      'Missing framework reader or proto reference')
version = int(ET.parse(gms/'AndroidManifest.xml').getroot().get(attr+'versionCode'))
table = (gms/'gmscompat_config').read_text().split('[[versionMap]]')[1].split('[[')[0]
rows = re.findall(r'^\[(\d+)\]\s+(\d+) (\d+)$', re.sub(r'#.*', '', table), re.M)
current = [(int(core), int(store)) for v, core, store in rows if int(v) <= version]
check(version == 1009 and current and current[-1] == (245099999, 84459999), 'Version map')
print(f'19 AppCompat entries, companion {version} maps Core and Store to {current[-1]}')
hooks = (fw/'core/java/com/android/internal/gmscompat/PlayStoreHooks.java').read_text()
session = (fw/'services/core/java/com/android/server/pm/PackageInstallerSession.java').read_text()
for key in ('maxGmsCoreVersion', 'maxPlayStoreVersion'):
    check(f'params.maxAllowedVersion = GmsHooks.config().{key};' in hooks, key)
check('mVersionCode <= params.maxAllowedVersion' in session, 'Missing installer cap check')
print('Staged reader, proto reference and version limit markers present')
