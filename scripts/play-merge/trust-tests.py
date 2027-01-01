#!/usr/bin/env python3
"""Host-only predicate tests and compilation of the library gate against Lineage APIs."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from trust import transform, policy, INPUT, LIB, GMS, ENTRY, APP, CREDENTIAL, check, sha256


def reject(call):
    try:
        call()
    except SystemExit:
        return
    raise AssertionError('invalid input accepted')


def test(frozen, out, before):
    tools = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin'
    jars = out / 'soong/.intermediates/frameworks/base'
    cp = ':'.join(map(str, (jars / 'framework-minus-apex/android_common/combined/framework.jar',
                             jars / 'framework/android_common/turbine-combined/framework.jar')))
    pins = dict(library=sha256(bytes([1])).hexdigest(), companion=sha256(bytes([2])).hexdigest())
    for invalid in (None, {}, {'library': pins['library']}, dict(pins, extra=''), dict(pins, library=''),
                    dict(pins, library='0' * 64), dict(pins, companion=pins['library']),
                    dict(pins, companion='x' * 64), dict(pins, companion=pins['companion'].upper())):
        reject(lambda: policy('factory', invalid))
    reject(lambda: policy('other', pins))
    reject(lambda: policy('disabled', pins))
    for name in INPUT:
        reject(lambda: transform(frozen, {**before, name: before[name] + b' '}))
    with TemporaryDirectory() as tmp:
        alternate = Path(tmp) / CREDENTIAL
        alternate.parent.mkdir(parents=True)
        alternate.write_bytes(before[CREDENTIAL])
        reject(lambda: transform(Path(tmp), before))
    snapshot = before.copy()
    for profile in ('disabled', 'test', 'factory'):
        values = None if profile == 'disabled' else pins
        after = transform(frozen, before, profile=profile, pins=values)
        check(before == snapshot and before.keys() == after.keys(), 'unexpected mutation')
        check({n for n in before if before[n] != after[n]} == set(INPUT), 'unexpected change set')
        check(after[CREDENTIAL] == (frozen / CREDENTIAL).read_bytes(), 'credential policy changed')
        check(after[ENTRY].index(b'!GmsCompatLib.isTrusted(appCtx)') <
              after[ENTRY].index(b'curPackageId = appInfoExt.getPackageId()'), 'late startup guard')
        lib = after[LIB]
        check(lib.index(b'candidate = trustedLibrary(appContext)') <
              lib.index(b'appContext.createPackageContext(') <
              lib.index(b'!same(candidate, trustedLibrary(appContext))') <
              lib.index(b'libCtx.getClassLoader()'), 'late library checks')
        check(after[APP].index(b'!GmsCompatLib.isTrusted(ctx)') <
              after[APP].index(b'cr.call('), 'late provider guard')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'TrustFixture.java').write_bytes((here / 'trust-fixture.java.in').read_bytes()
                .replace(b'@POLICY@', policy(profile, values)))
            for name in (LIB, GMS + 'IGmsCompatLib.java'):
                (root / Path(name).name).write_bytes(after[name])
            subprocess.run([tools / 'javac', '-proc:none', '-cp', cp, '-d', root,
                            *root.glob('*.java')], cwd=root, check=True)
            subprocess.run([tools / 'java', '-cp', root, 'TrustFixture', profile], cwd=root, check=True)
    print('Signer policy, package and provider simulation, and library API checks passed')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit('Usage: trust-tests.py FROZEN OUT POST_OWNER_REVIEW')
    frozen, out, review = (Path(p).resolve(strict=True) for p in sys.argv[1:])
    test(frozen, out, {n: (review / n).read_bytes() for n in (*INPUT, GMS + 'IGmsCompatLib.java')})
