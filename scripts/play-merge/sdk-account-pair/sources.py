"""Export the 1011 Core-only advisory as an Android library source set."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ACCOUNT = ROOT / 'sdk-account-check'
CORE = 'com.google.android.gms'


def pin(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('review ' + path.name)
    return path


def edit(text, old, new):
    if text.count(old) != 1:
        raise ValueError('source drift')
    return text.replace(old, new)


def plan():
    return run_path(str(pin(ROOT / 'sdk-split-plan/test.py',
                            'f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459')))


def sources():
    pin(ACCOUNT / 'AccountCheck.java', '1faf12a515819b6b77018c1e5c1aa9a2b3f2b430d99e8389339831c79e6a96d9')
    library = run_path(str(pin(ACCOUNT / 'sources.py',
                               '077852368aec53e29c01900f0d3c7ae839db5c24588c7434239b18bd232a1ec0')))
    src = library['sources']()
    versions = run_path(str(pin(ROOT / 'services-identity/prepare.py',
                                '7639760bce486e7eeff6980e5d18b17f9f18c16c7d76fd1bffd9b471d860bc0c')))['VERSIONS']
    splits = sorted(set(plan()['expected'](CORE, companion=1011)) - {'base'})
    install = pin(HERE / 'Install.java.in',
                  'c89fdd77fa1b5ae702f51b1c8a07d56490b8ccbe82658acf69d27b8e455e419f').read_text()
    src['Install.java'] = edit(install, '@SPLITS@', ',\n            '.join(f'"{s}"' for s in splits))

    snapshot = edit(src['Snapshot.java'], '263234035L', f'{versions[CORE]}L')
    snapshot = edit(snapshot, '    private static final String STORE = "com.android.vending";\n', '')
    src['Snapshot.java'] = edit(snapshot, '''            case STORE -> p.getLongVersionCode() == 85312740L
                    && signed(p.signingInfo, OLD_PIN, MAIN_PIN);
''', '')

    account = edit(src['AccountCheck.java'], '(CORE + ".persistent").equals(s.processName)',
                   'CORE.equals(s.processName)')
    account = edit(account, 'if (!Snapshot.reviewedSnapshot(first))', '''Install observed = new Install(first);
            if (!observed.matches(first))''')
    account = edit(account, 'expectedService(PackageManager pm, int uid)',
                   'expectedService(PackageManager pm, int uid, Install observed)')
    account = edit(account, 's.applicationInfo.enabled\n                && CORE.equals(s.applicationInfo.packageName)',
                   'observed.matches(s.applicationInfo)')
    start = account.index('            if (!registered(am)')
    end = account.index('        } catch', start)
    src['AccountCheck.java'] = account[:start] + '''            for (int i = 0; i < 2; i++) {
                if (!registered(am) || !expectedService(pm, uid, observed)
                        || !observed.matches(Snapshot.installed(pm, uid, CORE))) return false;
            }
            return users.isUserUnlocked();
''' + account[end:]
    return src


def manifest():
    return pin(ACCOUNT / 'AndroidManifest.xml',
               '77c26f16225549466b04d6ab04d75d534e4dc547f54004d8410e5fa291716563').read_bytes()


def export(root):
    files, xml = sources(), manifest()
    root.mkdir(mode=0o700)
    main = root / 'src/main'
    dest = main / 'java/org/redmagicworkstation/accountcheck'
    dest.mkdir(parents=True)
    (main / 'AndroidManifest.xml').write_bytes(xml)
    for name, text in files.items():
        (dest / name).write_text(text)
    return dest


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('sources.py NEW_PRIVATE_DIRECTORY')
    os.umask(0o077)
    export(Path(sys.argv[1]))
