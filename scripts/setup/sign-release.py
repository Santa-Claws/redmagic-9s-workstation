#!/usr/bin/env python3
"""Offline tiro signing. Never install a build from the rehearsal directory."""
import argparse
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import zipfile
import io
import shutil
import tempfile
import datetime
from concurrent.futures import ThreadPoolExecutor

BASE = Path(__file__).resolve().parents[2]
MIN_PATCH = '2026-12-01'
TEST = 'build/make/target/product/security/testkey'


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def records(z, name):
    for line in z.read('META/' + name + '.txt').decode().splitlines():
        if line.strip() and not line.startswith('#'):
            yield dict(item.split('=', 1) for item in shlex.split(line))


def check_patch(z, expected):
    datetime.date.fromisoformat(expected)
    props = z.read('SYSTEM/build.prop').decode().splitlines()
    levels = [s.split('=', 1)[1] for s in props if s.startswith('ro.build.version.security_patch=')]
    if levels != [expected] or expected < MIN_PATCH:
        raise ValueError(f'Blocked system patch {levels}, expected {expected} or floor {MIN_PATCH}')


def check_identity(z):
    lines = z.read('SYSTEM/build.prop').decode().splitlines()

    def prop(name):
        [value] = [s.split('=', 1)[1] for s in lines if s.startswith(name+'=')]
        return value

    fingerprint = prop('ro.build.fingerprint')
    description = prop('ro.build.description').split()
    if (prop('ro.build.version.release') != '16' or ':16/' not in fingerprint
            or prop('ro.system.build.fingerprint') != fingerprint
            or description[1:2] != ['16'] or prop('ro.product.system.device') != 'NX769J'
            or prop('ro.product.system.name') != 'NX769J-UN'):
        raise ValueError('Unexpected device or Android version in build identity')
    return fingerprint


def mappings(z, root):
    certs = {r['certificate'] for r in records(z, 'apkcerts')}
    payloads = {}
    containers = {}
    for row in records(z, 'apexkeys'):
        certs.add(row['container_certificate'])
        if row['private_key'] != 'PRESIGNED':
            containers[row['name']] = row['container_certificate'].removesuffix('.x509.pem')
            payloads[row['name']] = row['private_key']
    def key(prefix, name):
        return root / (prefix + hashlib.sha256(name.encode()).hexdigest()[:24])
    apk = {}
    for cert in sorted(certs - {'PRESIGNED'}):
        if not cert.endswith('.x509.pem'):
            raise ValueError(cert)
        old = cert.removesuffix('.x509.pem')
        apk[old] = root / 'releasekey' if old == TEST else key('apk-', old)
    if TEST not in apk:
        raise ValueError('Unknown default signing key')
    return apk, containers, {name: key('payload-', path) for name, path in payloads.items()}


def generate(path):
    if path.name.startswith('payload-'):
        run('openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:4096',
            '-out', str(path)+'.pem', stderr=subprocess.DEVNULL)
    else:
        key = subprocess.check_output(['openssl', 'genpkey', '-algorithm', 'RSA',
                                       '-pkeyopt', 'rsa_keygen_bits:2048'], stderr=subprocess.DEVNULL)
        run('openssl', 'pkcs8', '-topk8', '-nocrypt', '-outform', 'DER',
            '-out', str(path)+'.pk8', input=key)
        run('openssl', 'req', '-new', '-x509', '-sha256', '-days', '10000',
            '-subj', '/O=Redmagic Workstation/CN='+path.name, '-key', '/dev/stdin',
            '-out', str(path)+'.x509.pem', input=key)


def verify_avb(z, out):
    with tempfile.TemporaryDirectory(dir=out) as temp:
        for name in z.namelist():
            if name.startswith('IMAGES/') and name.endswith('.img'):
                z.extract(name, temp)
        vbmeta = Path(temp)/'IMAGES/vbmeta.img'
        header = vbmeta.read_bytes()[:256]
        if len(header) != 256 or header[:4] != b'AVB0' or header[120:124] != bytes(4):
            raise ValueError('Bad vbmeta or verification disabled')
        run('avbtool', 'verify_image', '--image', vbmeta, '--key',
            BASE/'private/signing/avb-rsa4096.pem', '--follow_chain_partitions')


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('target', type=Path)
    parser.add_argument('--init', action='store_true')
    parser.add_argument('--rehearse', action='store_true')
    parser.add_argument('--patch', default=MIN_PATCH)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    root = BASE / ('.release-test/keys' if args.rehearse else 'private/signing/release')
    with zipfile.ZipFile(args.target) as z:
        if not args.rehearse and not args.init:
            check_patch(z, args.patch)
            check_identity(z)
        apk, containers, payload = mappings(z, root)
    if args.init:
        root.mkdir(mode=0o700)
        root.chmod(0o700)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(generate, sorted(set(apk.values()) | set(payload.values()))))
        for path in root.iterdir():
            path.chmod(0o600)
        print('Generated', len(apk), 'certificates and', len(payload), 'payload keys')
        return
    out = BASE / '.release-test/rehearsal' if args.rehearse else args.output
    if not out or not out.is_absolute():
        parser.error('Absolute output directory required')
    for key in set(apk.values()) | set(payload.values()):
        suffixes = ['.pem'] if key.name.startswith('payload-') else ['.pk8', '.x509.pem']
        for suffix in suffixes:
            path = Path(str(key)+suffix)
            if not path.is_file() or path.stat().st_mode & 0o077:
                raise ValueError(f'Missing or exposed signing file {path.name}')
    out.mkdir(mode=0o700)
    out.chmod(0o700)
    with zipfile.ZipFile(args.target) as z:
        verify_avb(z, out)
    print('Input target-files AVB verified', flush=True)
    # Keep host-specific paths out of the embedded certificate ZIPs. ZipWrite
    # adjusts timestamps and modes, so give it writable copies of public certs.
    source = Path.cwd()
    target = args.target.resolve()
    with tempfile.TemporaryDirectory(dir=out) as stage:
        try:
            sign(Path(stage), source, target, out, root, apk, containers, payload, args)
        finally:
            os.chdir(source)


def sign(stage, source, target, out, root, apk, containers, payload, args):
    signed = out / 'signed-target.zip'
    ota = out / 'tiro.zip'
    lineage = Path('vendor/lineage/build/target/product/security/lineage.x509.pem')
    (stage/lineage).parent.mkdir(parents=True)
    shutil.copyfile(lineage, stage/lineage)
    (stage/'vendor/redmagic-private').symlink_to(source/'vendor/redmagic-private')
    for subdir in ('build', 'out', 'prebuilts', 'external', 'system'):
        (stage/subdir).symlink_to(source/subdir)
    (stage/'keys').mkdir(mode=0o700)
    for key in root.iterdir():
        if key.name.endswith('.x509.pem'):
            shutil.copyfile(key, stage/'keys'/key.name)
        else:
            (stage/'keys'/key.name).symlink_to(key)
    os.chdir(stage)
    root = Path('keys')
    apk = {old: root/new.name for old, new in apk.items()}
    payload = {name: root/key.name for name, key in payload.items()}
    options = []
    for old, new in apk.items():
        options.extend(['-k', f'{old}={new}'])
    # This branch passes apk_keys (indexed by filename) into GetApexKeys.
    # A plain -k leaves the original APEX container key in place.
    for name, old in containers.items():
        options.extend(['--extra_apks', f'{name}={apk[old]}'])
    for name, key in payload.items():
        options.extend(['--extra_apex_payload_key', f'{name}={key}.pem'])
    run('sign_target_files_apks', '-o', *options, target, signed)
    cert = root / 'releasekey.x509.pem'
    with zipfile.ZipFile(signed) as z:
        if not args.rehearse:
            check_patch(z, args.patch)
            identity = check_identity(z)
        verify_avb(z, out)
        for part in ('SYSTEM', 'RECOVERY/RAMDISK/system'):
            with zipfile.ZipFile(io.BytesIO(z.read(part+'/etc/security/otacerts.zip'))) as keys:
                expected = {cert.read_bytes()}
                if part.startswith('RECOVERY'):
                    expected.add(Path('vendor/lineage/build/target/product/security/lineage.x509.pem').read_bytes())
                if {keys.read(k) for k in keys.namelist()} != expected:
                    raise ValueError('Missing project certificate in '+part)
    run('ota_from_target_files', '-k', root/'releasekey', signed, ota)
    with zipfile.ZipFile(ota) as z:
        metadata = z.read('META-INF/com/android/metadata').decode().splitlines()
        if 'payload.bin' not in z.namelist() or 'pre-device=NX769J' not in metadata or 'ota-type=AB' not in metadata:
            raise ValueError('Unexpected OTA device or type')
        if not args.rehearse and 'post-build='+identity not in metadata:
            raise ValueError('OTA fingerprint differs from signed SYSTEM')
        if not args.rehearse and 'post-security-patch-level='+args.patch not in metadata:
            raise ValueError('OTA security patch mismatch')
    if os.getenv('PYTHONOPTIMIZE'):
        raise ValueError('Signature checker needs assertions enabled')
    run('check_ota_package_signature', cert, ota)


if __name__ == '__main__':
    main()
