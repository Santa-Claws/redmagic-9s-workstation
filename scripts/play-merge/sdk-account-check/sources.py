"""Return Java library sources. The Android build must also merge AndroidManifest.xml."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDENTITY = HERE.parent / 'sdk-identity'


def sources():
    data = (IDENTITY / 'SdkIdentity.java.in').read_bytes()
    if sha256(data).hexdigest() != 'e1ba412affe1c32073049b0a04338a0e3598951394952506b835d38a0e26cb98':
        raise ValueError('Review sdk-identity changes')
    source = data.decode()
    # Reuse just the installed-state and certificate predicates. No Binder or role APIs.
    def part(start, end):
        return source[source.index(start):source.index(end)]
    snapshot = ('package org.redmagicworkstation.accountcheck;\n'
                + part('import android.content.pm.ApplicationInfo;', '/** Identity checks')
                    .replace('import android.os.Binder;\n', '')
                + 'final class Snapshot {\n'
                + part('    private static final String CORE =', '    private static PackageInfo caller')
                + part('    private static boolean matches', '    private static boolean withinCaps')
                + '}\n')
    snapshot = snapshot.replace('private static PackageInfo installed', 'static PackageInfo installed')
    snapshot = snapshot.replace('private static boolean reviewedSnapshot', 'static boolean reviewedSnapshot')
    return {'AccountCheck.java': (HERE / 'AccountCheck.java').read_text(), 'Snapshot.java': snapshot}
