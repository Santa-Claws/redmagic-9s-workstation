"""Replay stock source routing and the Android 16 AM/WM source transformation."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile


def routes(frozen, stock, work, inventory, g, pinned, check):
    j = stock / 'soong/.intermediates/frameworks/base'
    core = 'frameworks/base/core/java/'
    server = 'frameworks/base/services/core/java/'
    for name, pin in {
        core + 'android/content/pm': '366cffd16d714e4634fc3346586490de65459ce6792f91b269b227414e09f975',
        server + 'com/android/server/am': 'c541d8ea4efc12b819b6965fb48f794ff1ab21f190ab672bb041112820fe0747',
        server + 'com/android/server/pm': 'fc920bdde711e69b0f544ccbdd04d9f747a6e92f53e1705a62b39b2147690b28',
    }.items():
        pinned(frozen, name + '/Android.bp', pin)

    def javac(module, expected):
        path = j / module / 'android_common/javac'
        names = {p.name for p in path.glob('*.rsp')}
        check(g.fingerprint_files(path, names, '') == expected, 'javac input shards ' + module)
        return Counter(word for k in names for word in (path / k).read_text().split())

    boot = javac('framework-minus-apex', '8514ccc35514a7b113d0de51efdc02740ee604e798b7490720c76b267662680d')
    srv = javac('services/core/services.core.unboosted', '4d70e9e3cde0753fd4b68588185725e78b771835152f7a1fea060803176cd64b')
    # Confirm the same stock AIDL selection in the boot implementation and both header targets.
    prefix = '    command = rm -rf out/soong/.intermediates/frameworks/base/framework-minus-apex'
    with (stock / 'soong/build.lineage_tiro.5.ninja').open() as src:
        raw = [v for v in src if v.startswith(prefix)]
    for suffix, pin in {
        '': '53d1fcc4b015b2ee3e31b29a8f261f6aede67df0dfa455f288006b832b0841d6',
        '-headers': '065da54563ae8fefbb2b2946a687141045797492a5441d78bc6bd3f0ffe37d80',
        '-intdefs': 'fc3b406d5b0c9fd9525e23135f3c31a41105be614439a5e28d9c6ce077418b8b',
    }.items():
        rules = [v for v in raw if v.startswith(prefix + suffix + '/android_common/gen/aidl/aidl')]
        check(len(rules) == 47 and sha256(''.join(rules).encode()).hexdigest() == pin, 'AIDL edges')
        for k, (before, _) in inventory.items():
            if k.endswith('.aidl'):
                check(sum(k in line for line in rules) == int(bool(before)), 'unexpected AIDL route ' + k)
    headers = Counter(pinned(j, 'framework-minus-apex-headers/android_common/turbine/framework.jar.rsp',
                             '5bc38d6c4bf0b9b48715dd02f15418649343a403c684d25f76a32ec9c54979da').read_text().split())
    srv_headers = Counter(pinned(j, 'services/core/services.core.unboosted/android_common/turbine/'
                                   'services.core.unboosted.jar.rsp',
                                 '67118d0b4e5fa0ad8365da23f462cd6e6b6e6655aee18fac5c0e089dd9962687').read_text().split())
    factory = j / 'services/core/services.core.protologsrc/android_common'
    proto = pinned(factory, 'genrule.sbox.textproto',
                   'faf23a5f947d918d12746469b4bfecd4c802b76f87b410ed9aee85bfdfa0c1ea').read_text()
    entries = re.findall(r' from: "(frameworks/[^"]+\.java)"', proto)
    check(g.fingerprint_files(frozen, entries, '') == 'a880d15bd87561c38008e2a65afdd3de550e7fe8e3a4facd79a28d149488d69a',
          'AM/WM sources')
    # The inventory pins the exact added paths against the reviewed stock glob exclusions.
    transformed = set()
    for k, (before, _) in inventory.items():
        am = k.startswith(server + 'com/android/server/am/')
        b = int(bool(before) and k.startswith(core) and k.endswith('.java'))
        s = int(bool(before) and k.startswith(server) and not am)
        check(boot[k] == headers[k] == b and srv[k] == srv_headers[k] == s and
              entries.count(k) == int(am and bool(before)), 'unexpected source route ' + k)
        if am:
            transformed.add(k)
    check(len(transformed) == 4, 'AM changes')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        transform(frozen, j, factory, work / 'tree', entries, transformed, Path(tmp), pinned, check)


def transform(frozen, j, factory, tree, entries, changed, tmp, pinned, check):
    java = pinned(frozen, 'prebuilts/jdk/jdk21/linux-x86/bin/java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    tool = pinned(j, 'tools/protologtool/protologtool/linux_glibc_common/combined/protologtool.jar',
                  'e0e6751bea8b8cc58d6768c34f5a274f093058b6adfc70a455766011c48379e5')
    groups = pinned(j, 'core/java/protolog-groups/android_common/combined/protolog-groups.jar',
                    'e942761944cba73af18c2dd92404705bd67b75058ca7b61f80030e749744c80e')
    reference = pinned(factory, 'gen/services.core.protolog.srcjar',
                       '5564cc33f22fb19870185e970ba01814c57878343a2e054e3de943f0dbef8e8e')
    shutil.copyfile(groups, tmp / 'groups.jar')
    for name in set(entries) | changed:
        dest = tmp / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile((tree if name in changed else frozen) / name, dest)
    sources = sorted(set(k for k in entries if '/services/' in k) | changed)
    # The stock parallel formatter occasionally varies spaces on unchanged WM calls.
    # Require byte parity with one ProtoLogTool worker instead of ignoring whitespace.
    subprocess.run([java, '-Xmx1g', '-XX:ActiveProcessorCount=1', '-Djava.io.tmpdir=.', '-jar', tool,
                    'transform-protolog-calls', '--protolog-class', 'com.android.internal.protolog.ProtoLog',
                    '--loggroups-class', 'com.android.internal.protolog.WmProtoLogGroups', '--loggroups-jar',
                    'groups.jar', '--viewer-config-file-path', '/etc/core.protolog.pb',
                    '--output-srcjar', 'result.srcjar', *sources], cwd=tmp, env={'HOME': str(tmp), 'LANG': 'C.UTF-8'},
                   timeout=180, check=True, stdin=subprocess.DEVNULL)

    def normalized(archive):
        # ProtoLogTool.kt hashes ordered source names and the loggroups-jar path.
        with ZipFile(archive) as z:
            impl, = (k for k in z.namelist() if re.fullmatch(r'gen/com/android/internal/protolog/ProtoLogImpl_\d+\.java', k))
            key = Path(impl).stem
            data = {k.replace(key, 'Impl'): z.read(k).replace(key.encode(), b'Impl') for k in z.namelist()}
            check(len(data) == len(z.namelist()), 'duplicate source')
            return data

    old, current = normalized(reference), normalized(tmp / 'result.srcjar')
    check(set(current) == set(sources) | {'gen/com/android/internal/protolog/Impl.java'}, 'AM/WM output list')
    check(set(old) == set(current) - {k for k in changed if not (frozen / k).exists()}, 'stock AM/WM output list')
    for k, value in current.items():
        check(value == ((tree / k).read_bytes() if k in changed else old[k]), 'unexpected transformation ' + k)
    print('Matched boot and service source routes. Verified', len(sources), 'AM/WM sources plus generated ProtoLogImpl.')
