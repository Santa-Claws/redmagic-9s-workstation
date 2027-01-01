"""Verify only the reviewed catalog and holder. No updater or network access."""
import hashlib
from pathlib import Path
import re
import runpy
import subprocess
import sys
import zipfile

here = Path(__file__).resolve().parent.parent
index = runpy.run_path(str(here / 'play-index.py'))
require, read = index['require'], index['read']
pkg, _, signer = runpy.run_path(str(here.parent / 'play/stage.py'))['CONFIG']['GmsCompatConfig']
catalog, cache, tools, jdk = map(Path, sys.argv[1:])
signed = read(catalog / 'metadata.1.0.sjson', 4 * 1024**2)
require(hashlib.sha256(signed).hexdigest() == index['FIRST_SHA256'], 'Wrong snapshot')
packages = index['verified'](read(catalog / 'build.gradle.kts', 128 * 1024), signed,
                             index['FIRST_TIME'])
holder = packages[pkg]
require(index['candidate'](holder, 1009) == 179 and holder['noCode'] is True and
        holder['signatures'] == [signer], 'Unexpected holder metadata')
variant = holder['variants']['179']
apk = Path('holder.apk')
data = read(cache / 'base.apk', 24755)
require(variant['apks'] == ['base.apk'] and variant['apkSizes'] == [len(data)] and
        variant['apkHashes'] == [hashlib.sha256(data).hexdigest()], 'Holder hash or size')
apk.write_bytes(data)
cert = subprocess.check_output([jdk / 'java', '-jar', tools / 'lib/apksigner.jar', 'verify',
                                '--print-certs', apk], text=True)
require(re.findall(r'^Signer #\d+ certificate SHA-256 digest: (\w+)$', cert, re.M) == [signer],
        'Wrong signer')
info = subprocess.check_output([tools / 'bin/aapt2', 'dump', 'badging', apk], text=True)
require(info.startswith(f"package: name='{pkg}' versionCode='179' ") and
        "minSdkVersion:'32'" in info.splitlines(), 'APK identity mismatch')
source = read(cache / 'gmscompat_config', 13869)
require(hashlib.sha256(source).hexdigest() ==
        '696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd',
        'Unreviewed source')
with zipfile.ZipFile(apk) as z:
    names = z.namelist()
    require(len(names) == len(set(names)) and not any(n.endswith(('.dex', '.so')) for n in names)
            and z.getinfo('gmscompat_config').file_size == len(source)
            and z.read('gmscompat_config') == source, 'Wrong holder contents')
Path('179').write_bytes(source)
print('Verified holder 179 hash, signer, package version and exact source payload')
