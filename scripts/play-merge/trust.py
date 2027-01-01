#!/usr/bin/env python3
"""Gate library loading and companion RPC. The default host transform disables both."""
from hashlib import sha256
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, replace_block

JAVA = 'frameworks/base/core/java/'
GMS = JAVA + 'com/android/internal/gmscompat/'
LIB = GMS + 'GmsCompatLib.java'
APP = GMS + 'GmsCompatApp.java'
ENTRY = JAVA + 'android/app/compat/gms/GmsCompat.java'
CREDENTIAL = JAVA + 'android/credentials/CredentialOption.java'
STOCK_CREDENTIAL = 'd65fc8e102bbe419b624dd8f640ec91c182f495a02930145a3406de92da924de'
INPUT = {
    CREDENTIAL: '5eb4e889a37caf7e7ef1baddadfb0078488466c05614d6dfa8668cb27b6cf86b',
    LIB: '92c2bf1b10d74156c075136c6d573dfc48f0d2f59ffa237ce42bf320958eded5',
    APP: '81eae49a80cf71c96a96dcf3e0fb8996901b4882e1a39b1ccd3270a619a2bfaa',
    ENTRY: 'de0f5a7713293e8216ecfe7aad794b2bbad0d6d0b23d2e0f957603c1a63b7c6d',
}


def once(data, old, new):
    check(data.count(old) == 1, old)
    return data.replace(old, new)


def policy(profile, pins):
    source = Path(__file__).with_name('trust.java.in').read_bytes() + b"\n"
    if profile == 'disabled':
        check(pins is None, 'disabled policy accepts no pins')
        values = [b'null', b'null']
    else:
        check(profile in ('factory', 'test'), 'unknown profile')
        check(type(pins) is dict and set(pins) == {'library', 'companion'}, 'expected two signer pins')
        values = []
        for role in ('library', 'companion'):
            value = pins[role]
            check(type(value) is str and re.fullmatch('[0-9a-f]{64}', value)
                  and len(set(value)) > 1, 'invalid signer pin')
            values.append(b'"' + value.encode('ascii') + b'"')
        check(values[0] != values[1], 'independent signers required')
    return once(once(source, b'@LIB_PIN@', values[0]), b'@APP_PIN@', values[1])


def transform(frozen, before, *, profile='disabled', pins=None):
    for name, digest in INPUT.items():
        check(name in before and sha256(before[name]).hexdigest() == digest, name)
    after = before.copy()
    # Do not relax explicit provider requirements or call the companion outside gated clients.
    original = (frozen / CREDENTIAL).read_bytes()
    check(sha256(original).hexdigest() == STOCK_CREDENTIAL, CREDENTIAL)
    after[CREDENTIAL] = original
    start = b'    private static IGmsCompatLib instance;'
    data = once(before[LIB], start, policy(profile, pins) + start)
    data = replace_block(data, b'            android.content.pm.ApplicationInfo candidate =',
                         b'            int flags =', b'''            candidate = trustedLibrary(appContext);
            if (candidate == null) throw new SecurityException("Untrusted compatibility packages");
''')
    data = once(data, b'        Context libCtx;',
                b'        Context libCtx;\n        android.content.pm.ApplicationInfo candidate;')
    after[LIB] = replace_block(data, b'        // Only load code', b'        IGmsCompatLib lib;',
        b'''        if (!same(candidate, libCtx.getApplicationInfo())
                || !same(candidate, trustedLibrary(appContext))) {
            throw new SecurityException("Compatibility library changed");
        }

''')
    # Before role flags, hooks, or any library initialization. Avoid PM access in ordinary apps.
    start = b'        curPackageId = appInfoExt.getPackageId();'
    after[ENTRY] = once(before[ENTRY], start, b'''        if ((isEnabledFor(appInfo)
                || appInfoExt.hasFlag(AppInfoExtFlag.HAS_GMSCORE_CLIENT_LIBRARY))
                && !GmsCompatLib.isTrusted(appCtx)) {
            return;
        }
''' + start)
    data = before[APP]
    for method in (b'IGms2Gca iGms2Gca()', b'IClientOfGmsCore2Gca iClientOfGmsCore2Gca()'):
        head = b'    public static ' + method + b' {'
        data = once(data, head, head + b'''
        if (!GmsCompatLib.isTrusted(GmsCompat.appContext())) {
            throw new SecurityException("Compatibility service unavailable");
        }''')
    start = b'        String authority = RPC_PROVIDER_AUTHORITY;'
    data = once(data, start, b'        if (!GmsCompatLib.isTrusted(ctx)) return null;\n' + start)
    point = b'        DeathRecipient.register(binder);'
    data = once(data, b'        IBinder binder = bundle.getBinder(KEY_BINDER);',
                b'        IBinder binder = bundle == null ? null : bundle.getBinder(KEY_BINDER);')
    after[APP] = once(data, point, b'''        if (binder == null || !GmsCompatLib.isTrusted(GmsCompat.appContext())) {
            throw new SecurityException("Compatibility service unavailable");
        }
''' + point)
    return after


if __name__ == '__main__':
    run_stage(transform, __doc__)
