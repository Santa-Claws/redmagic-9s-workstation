"""Offline lifecycle replay over frozen framework methods and synthetic private records."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def pinned(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(path.name)
    return raw.decode()


def cut(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def method(text, start):
    return cut(text, '    ' + start, '\n    }') + '\n    }'


def stage(base):
    server = base / 'services/core/java/com/android/server'
    core = base / 'core/java/android'
    am = server / 'am'
    session = pinned(server / 'pm/PackageInstallerSession.java',
                     '2ab7e9c17aa9db1475b9e264e8fb5a4f94a770cfd3b4923495cc09c957e68f4c')
    installer = pinned(core / 'content/pm/PackageInstaller.java',
                       '8cd253018c5b19e6dfa954e1129021c60437d10e66ded6680ddbe5bdb8cbc457')
    manager = pinned(core / 'content/pm/PackageManager.java',
                     '76a78c84e2e1cfae64a3d6a2d9f44a035e0615aa2c071cb034c007964dcf6d21')
    service = pinned(am / 'ActivityManagerService.java',
                     '9e555d20e0bb3c79f4f654204f53bcc6e70604f06a8028d2eaf260164ac363a6')
    helper = pinned(am / 'ContentProviderHelper.java',
                    'dec65b94d9669541b29b97099fdaaff3cfe59472075ea0ef65c93aa583ad5b2e')
    maps = pinned(am / 'ProviderMap.java',
                  'd6dace195699ea4759fdd3ca150e42645329c2bb471d2c87c6642b695f1ed9ec')
    process = pinned(am / 'ProcessProviderRecord.java',
                     '5d2e0ac23a0635bed818644d4973c3d394b4395d3611318caae653e2168a71ad')
    state = pinned(am / 'ProcessStateController.java',
                   'af3c14b88e8d977e50b2caf812457bfabadd7655aa283bc109f7974f19b9dfde')
    thread = pinned(core / 'app/ActivityThread.java',
                    '394e70067e4b4b675f7d38f924137837cf01daf062422217084b495e0efbec7a')
    binder = pinned(core / 'os/Binder.java',
                    'ac64f02cb70305b850942b052c6fa2329197c291a3b9cbf08bba611ecdc5c114')
    # Include actual flag-clearing code for full and inherited installs. Omit APK reading.
    full = cut(session, '            // Full installs must include a base package',
               '            if (baseApk.isSplitRequired()')
    inherit = cut(session, '            // Inherit base if not overridden.',
                  '            final File packageInstallDir')
    retire = method(helper, 'boolean removeDyingProviderLocked(')
    retire = retire.replace(cut(retire, '        for (int i = cpr.connections.size()',
                                '        if (inLaunching && always)'), '')
    publish = cut(helper, '                ContentProviderRecord dst = r.mProviders.getProvider(src.info.name);',
                  '                boolean wasInLaunchingProviders')
    replacement = method(thread, 'void handleDispatchPackageBroadcast(')
    if 'pkgInfo.updateApplicationInfo(' not in replacement or 'mProviderMap' in replacement:
        raise ValueError('replacement behavior')
    fields = {
        'FLAG': cut(manager, 'public static final int INSTALL_DONT_KILL_APP =', ';'),
        'SET': cut(installer, '        public void setDontKillApp(', '\n        }') + '\n        }',
        'FULL': full, 'INHERIT': inherit,
        'MAP': cut(maps, '    private final HashMap<String, ContentProviderRecord> mSingletonByName',
                   '    private boolean dumpProvidersByClassLocked('),
        'REGISTRY': '\n'.join(method(process, name) for name in [
            'ContentProviderRecord getProvider(', 'void installProvider(', 'void removeProvider(']),
        'REMOVE': method(state, 'public void removePublishedProvider('),
        'DISABLE': cut(service, '        // Clean-up disabled providers.',
                       '        // Clean-up disabled broadcast receivers.'),
        'RETIRE': retire,
        'PUBLISH': publish,
        'LOCAL': method(binder, 'public boolean isBinderAlive('),
        'ACQUIRE': method(thread, 'public IContentProvider acquireExistingProvider('),
        'DIED': method(thread, 'void handleUnstableProviderDiedLocked('),
    }
    src = Path(__file__).with_name('Retire.java.in').read_text()
    for name, body in fields.items():
        key = '@' + name + '@'
        if src.count(key) != 1:
            raise ValueError(name)
        src = src.replace(key, body)
    return src


def main(frozen):
    java = frozen / 'prebuilts/jdk/jdk25/linux-x86/bin/java'
    if sha256(java.read_bytes()).hexdigest() != '48880bfbbd7c37c7f89c27eeef9a6d22a8be37e071accf39fafad0f0cec9d968':
        raise ValueError('JDK')
    source = stage(frozen / 'frameworks/base')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'Retire.java'
        path.write_text(source)
        subprocess.run([java, '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Xmx96m', '-Djava.io.tmpdir=' + tmp, path.name], cwd=tmp,
                       env=dict(HOME=tmp, TMPDIR=tmp, LC_ALL='C.UTF-8', PATH='/usr/bin:/bin'),
                       check=True, timeout=30)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('test.py FROZEN')
    main(Path(sys.argv[1]).resolve(strict=True))
