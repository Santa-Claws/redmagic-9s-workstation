"""Read-only API 36 receiver and two-rule audit for both reviewed Core clusters."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
CORE = 'com.google.android.gms'
CASES = {1009: (263234035, CORE + '.persistent'), 1011: (264032035, CORE)}
RULES = {('com.google.android.metrics', 'add_external_experiment_ids'),
         (CORE + '.backup', 'PhotosReliability__log_bbg1_backup_state_from_scheduled_task')}
TARGETS = {
    CORE + '.phenotype.FLAG_OVERRIDE': (CORE + '.phenotype.service.FlagOverrideReceiver',
                                       CORE + '.permission.PHENOTYPE_OVERRIDE_FLAGS', 'true'),
    'com.google.gservices.intent.action.GSERVICES_OVERRIDE': (
        CORE + '.gservices.provider.GservicesOverrideReceiver',
        'com.google.android.providers.gsf.permission.WRITE_GSERVICES', '@0x7f05003d'),
}


def check(ok):
    if not ok:
        raise ValueError('unexpected input')


def pin(file, digest):
    check(sha256(file.read_bytes()).hexdigest() == digest)
    return file


def rejected(call, *args):
    try:
        call(*args)
    except ValueError:
        return
    raise AssertionError('negative control accepted')


def rules(text):
    # Exact v179 syntax only. Require a single unconditional literal in each namespace.
    check(text.startswith('[[flags]]\n') and text.count('[[flags]]') == 1)
    namespace, found = None, []
    for line in text.removeprefix('[[flags]]\n').partition('[[')[0].splitlines():
        if line.startswith('['):
            namespace = line[1:-1]
        elif line and not line.startswith('#'):
            key, *values = line.split()
            if (namespace, key) in RULES:
                check(values == ['false'])
                found.append((namespace, key))
    check(len(found) == 2 and set(found) == RULES)


def declarations(tree, base, process, found):
    tree = re.sub(r'http://schemas.android.com/apk/res/android:(\w+)\(0x[0-9a-f]+\)', r'\1', tree)
    for block in re.split(r'(?m)^ {12}E: ', tree):
        if not block.startswith('receiver '):
            continue
        attrs = dict(re.findall(r'(?m)^ {14}A: (\w+)=([^ \n]+)', block))
        for action, (name, permission, enabled) in TARGETS.items():
            if f'A: name="{action}"' in block:
                check(base and action not in found and attrs.get('name') == f'"{name}"'
                      and attrs.get('permission') == f'"{permission}"'
                      and attrs.get('enabled') == attrs.get('exported') == enabled
                      and attrs.get('process') == '@' + process)
                found.add(action)


def resources(dumps, name, value):
    # Require one unqualified default across the entire selected English cluster.
    rows = [(base, key, body) for base, text in dumps for key, label, body in re.findall(
        r'^    resource (0x[0-9a-f]+) (\S+)\n((?:^      .*\n)*)', text, re.M) if label == name]
    check(len(rows) == 1 and rows[0][0] and rows[0][2].strip() == '() ' + value)
    return rows[0][1]


def audit(tools, folder, plan, verify, package, companion):
    version, process = CASES[companion]
    index = verify['index']
    _, history, count = verify['EXPECTED'][CORE]
    check(index['candidate'](package, companion) == version and history[-1] in package['signatures'])
    variant = package['variants'][str(version)]
    files = {key: (size, digest) for key, size, digest in zip(
        variant['apks'], variant['apkSizes'], variant['apkHashes'], strict=True)
        if key == 'split_config.en.apk' or not re.fullmatch(r'split_config\.[a-z]{2}\.apk', key)}
    check(len(files) == count and set(files) == {p.name for p in folder.iterdir()})
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(verify['inspect'], tools, folder / key, CORE, variant, history, *info)
                for key, info in files.items()]
        check(set().union(*(job.result()[1] for job in jobs)) == set(variant['abis']))
    aapt = tools / 'aapt2'
    plan['inspect'](aapt, CORE, folder, companion=companion)

    def dump(*args):
        return verify['output'](aapt, 'dump', *args)

    data = [(key == 'base.apk', dump('resources', folder / key)) for key in files]
    ref = resources(data, 'string/common_persistent_process', '"' + process + '"')
    check(resources(data, 'bool/sdkLevelIsAtLeast34', 'true') == '0x7f05003d')
    # A split duplicating the base definition must never win by scan order.
    rejected(resources, data + [(False, next(text for base, text in data if base))],
             'string/common_persistent_process', '"' + process + '"')
    found = set()
    for key in files:
        tree = dump('xmltree', '--file', 'AndroidManifest.xml', folder / key)
        declarations(tree, key == 'base.apk', ref, found)
        if key == 'base.apk':
            for _, permission, _ in TARGETS.values():
                rejected(declarations, tree.replace(permission, 'wrong.permission'), True, ref, set())
            rejected(declarations, tree, True, '0x00000000', set())
    check(found == TARGETS.keys())
    print(f'PASS {companion} Core {version}, {count} signed APKs, two guarded receivers, {process}')


def main():
    if len(sys.argv) != 5:
        sys.exit('receivers.py FROZEN STOCK_OUT CATALOG CACHE')
    frozen, stock, catalog, cache = [Path(s).resolve(strict=True) for s in sys.argv[1:]]
    tools = stock / 'host/linux-x86/bin'
    plan = run_path(str(pin(ROOT / 'sdk-split-plan/test.py',
                           'f8a8fc6c9798b47405edace7948b8a913d527a7d25877b67516b370abbbbe459')))
    verify = run_path(str(plan['verify_tools'](frozen, tools)))
    index = verify['index']
    metadata = index['read'](catalog / 'metadata.1.0.sjson', 4 * 1024**2)
    check(sha256(metadata).hexdigest() == index['FIRST_SHA256'])
    packages = index['verified'](index['read'](catalog / 'build.gradle.kts', 128 * 1024),
                                 metadata, index['FIRST_TIME'])
    pin(ROOT.parent / 'play/stage.py', 'b0558124a44d95ca7a8a6a5cfad9f8e92e09f86c7c80fe767ce1d16c6a772850')
    lookup = pin(ROOT / 'services-startup-flags/FlagLookup.java',
                 '25ab9e07906f1e915e5909e4f0d2f041e82671f22705a749e7b819303a760a48').read_text()
    check(set(re.findall(r'\b[A-Z_]+\("([^"]+)",\s*"([^"]+)"\)', lookup)) == RULES)
    jdk = frozen / 'prebuilts/jdk/jdk25/linux-x86/bin'
    with TemporaryDirectory() as tmp:
        os.environ.clear()
        os.environ.update(HOME=tmp, TMPDIR=tmp, PATH=str(jdk) + ':/usr/bin:/bin', LC_ALL='C.UTF-8')
        holder = pin(ROOT / 'config-candidate/check.py',
                     'b6263f5236b35b619f77b67f6d68ed1fd707bb803f137a52ec9ee56fe1a896c8')
        subprocess.run([sys.executable, '-IB', holder, catalog, cache,
                        frozen / 'prebuilts/sdk/tools/linux', jdk], cwd=tmp, check=True,
                       timeout=60, capture_output=True)
        payload = (Path(tmp) / '179').read_text()
        rules(payload)
        for _, key in RULES:
            rejected(rules, payload.replace(key + ' false', key + ' true'))
            rejected(rules, payload.replace(key + ' false', key + ' false IF_NONE_OF'))
        print('PASS signed v179, two unconditional false rules')
        for companion, (version, _) in CASES.items():
            audit(tools, catalog / CORE / str(version), plan, verify, packages[CORE], companion)


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
        print('PASS 12 negative controls. No delivery.')
    except Exception:
        sys.exit('Receiver audit failed. Check the pinned inputs and frozen tools.')
