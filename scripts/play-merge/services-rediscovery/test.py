#!/usr/bin/env python3
"""Re-evaluate source membership in a private, offline Soong Android fixture."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from runpy import run_path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
helper = HERE.parent / 'services-platform/test.py'
if sha256(helper.read_bytes()).hexdigest() != '56d4609a73487eaf0d5fb65c58ac1e8c83a6be4aaf8c42172b610386739e6bf0':
    raise ValueError('review platform helper')
platform = run_path(str(helper))
check, pinned, graph, groups = [platform[k] for k in ('check', 'pinned', 'graph', 'GROUPS')]
BASE = 'frameworks/base/'
BPS = {
    'core/java': ('b4159c828a0602aa40d4e1d208794b0f684b002e3079329a407af8fa57521963',
                  ['framework-core-sources', 'framework-ravenwood-sources', 'dropboxmanager_aidl_sources',
                   'dynamic_instrumentation_manager_aidl_sources']),
    'core/java/android/content/pm': ('366cffd16d714e4634fc3346586490de65459ce6792f91b269b227414e09f975',
                                    ['framework-pm-sources']),
    'services/core': ('3539d8cd52add6033d1353537dbeb98b43fdad61629cf3260db03bde3ca71828',
                      ['services.core-sources-am-wm', 'services.core-sources']),
    'services/core/java/com/android/server/pm': (
        'fc920bdde711e69b0f544ccbdd04d9f747a6e92f53e1705a62b39b2147690b28', ['framework-pm-service-sources']),
    'nfc-non-updatable': ('2a52c7a3c473ee96bbc4f21afeffcd59efa70c45d5848353b863bd26a512446e',
                          ['framework-nfc-non-updatable-sources']),
    'packages/NetworkSecurityConfig': ('412fa2639acab3e5fd5b0b8bfb0e99d87a11df03cd36ec51a652f1d070390600',
                                       ['framework-network-security-config-sources']),
}
GENERATORS = ('messagequeue-gen', 'ranging_stack_mock_initializer', 'anomaly_detector_mock_initializer',
              'systemfeatures-gen-srcs')


def request(frozen, stage, out):
    flags = json.loads(platform['audit'].regular(out, 'soong/soong.lineage_tiro.variables').read_bytes())
    check(flags['BuildFlags']['RELEASE_CONSCRYPT_NSC'] == '' and
          flags['BuildFlagTypes']['RELEASE_CONSCRYPT_NSC'] == 'unspecified', 'release flag changed')
    modules = {}
    for folder, (digest, names) in BPS.items():
        name = BASE + folder + '/Android.bp'
        text = pinned(frozen, name, digest).read_text()
        blocks = re.findall(r'^filegroup \{\n.*?^\}\n', text, re.M | re.S)
        selected = [block for block in blocks if re.search(r'^    name: "([^"]+)",', block, re.M)[1] in names]
        check(len(selected) == len(names), 'filegroup selection')
        modules[name] = '\n'.join(selected)

    files = []
    for folder in ('core/java', 'services/core/java', 'nfc-non-updatable/java', 'packages/NetworkSecurityConfig'):
        for item in sorted((frozen / BASE / folder).rglob('*')):
            check(not item.is_symlink(), 'symlink in source region')
            if item.suffix in ('.java', '.aidl') and item.is_file():
                files.append(item.relative_to(frozen).as_posix())
    inventory = json.loads((stage / 'inventory.json').read_bytes())
    added = sorted(path for path, (before, _) in inventory.items() if not before)
    check(all(name.endswith(('.java', '.aidl')) for name in added), 'unexpected addition')

    # Carry a distinct dependency marker for each generator. Never forward these to a compiler.
    markers = []
    for dep in GENERATORS:
        leaf = dep + '.marker'
        markers.append(BASE + 'core/java/' + leaf)
        modules[BASE + 'core/java/Android.bp'] += f'filegroup {{ name:"{dep}", srcs:["{leaf}"] }}\n'

    nfc = [BASE + 'nfc-non-updatable/' + path for path in
           re.findall(r'"(java/[^"]+)"', modules[BASE + 'nfc-non-updatable/Android.bp'])]
    nsc = [path for path in files if path.startswith(BASE + 'packages/NetworkSecurityConfig/platform/src/')]
    check(len(nfc) == 7 and nsc, 'auxiliary sources')

    def expected(rows):
        aidl, java, direct, am, wm, pm_aidl, pm_java, pm_service = (rows[k] for k in groups)
        return {'framework-core-sources': aidl + java + nfc + markers + nsc,
                'services.core-sources': direct, 'services.core-sources-am-wm': am + wm,
                'framework-pm-sources': pm_java + pm_aidl, 'framework-pm-service-sources': pm_service}

    stock = expected({k: row['Matches'] for k, row in platform['read_groups'](out).items()})
    candidate = expected(json.loads((stage / 'groups.json').read_bytes()))
    check(set(added) == set().union(*candidate.values()) - set().union(*stock.values()), 'addition coverage')
    for name in stock:
        bp = BASE + ('services/' if name.startswith('services.') else '') + 'Android.bp'
        modules.setdefault(bp, '')
        modules[bp] += f'filegroup {{ name:"consumer-{name}", srcs:[":{name}"] }}\n'
    return dict(Modules=modules, Stock=files + markers, Added=added, Expected=dict(stock=stock, candidate=candidate))


def replay(frozen, tmp):
    digest = sha256()
    for folder in ('build/soong/android', 'build/blueprint'):
        for path in sorted((frozen / folder).glob('*.go')):
            if not path.name.endswith('_test.go'):
                digest.update(path.name.encode() + b'\0' + sha256(path.read_bytes()).digest())
    check(digest.hexdigest() == '4f4326170677f7b0241c121429ede87fb123ba3131b279c6e63a24ffb0234375',
          'review Soong or Blueprint sources')
    work = pinned(frozen, 'build/soong/go.work',
                  '4a14704afe1d991d1296ffe29314eaeb8bc2449c9fe2b52fb71663d5e06f6ccc')
    # Keep the original replacement graph and point it at the immutable local modules.
    def absolute(match):
        path = (work.parent / match[0]).resolve(strict=True)
        check(path.is_relative_to(frozen) and not re.search(r'\s', str(path)), 'workspace path')
        return str(path)
    ws = re.sub(r'(?<=[\t ])\.[^\n]*', absolute, work.read_text())
    (tmp / 'go.work').write_text(ws.replace('use (\n', 'use (\n\t.\n'))
    (tmp / 'go.mod').write_text('module rediscovery\n\ngo 1.23\n')
    shutil.copyfile(pinned(HERE, 'discovery_test.go',
                           '335375b9e81a4b811bb7cf95556168b55e51c9a6aefa0d7676101f4a73b019b1'),
                    tmp / 'discovery_test.go')
    go = frozen / 'prebuilts/go/linux-x86'
    compiler = pinned(go, 'bin/go', '467614dc12ce73e28cc9aa8d28bdef259ada3bcc4392f205aaaed6fff44d8cab')
    for name, digest in {
        'compile': 'a00ef33aebc7b6ff0fe84295669c3df29e9f52186bdda58ac7ae8c0237f03194',
        'asm': 'e612b260f3c86e0b9ef0a09ec32c362e4dd69022f39289b10cebc7d90ddc797d',
        'link': '92bb04d577c279b4e21dc00a03dc5ea3d8344ce9e80978187d2ae062c39a55ce',
        'buildid': '48cfaf825881df4cc5a8b3d98cd1dd0dec0981b8ce4b46e12360d927a954e525',
    }.items():
        pinned(go, 'pkg/tool/linux_amd64/' + name, digest)
    env = dict(HOME=str(tmp), TMPDIR=str(tmp), GOCACHE=str(tmp / 'cache'), GOROOT=str(go),
               GOWORK=str(tmp / 'go.work'), PATH='/usr/bin:/bin', GOENV='off', GOTOOLCHAIN='local',
               GOPROXY='off', GOSUMDB='off', CGO_ENABLED='0', GOMAXPROCS='3', GOMODCACHE=str(tmp / 'mods'))
    for command in ([compiler, 'test', '-c', '-vet=off', '-trimpath', '-buildvcs=false', '-o', 'probe', '.'],
                    [tmp / 'probe', '-test.v', '-test.timeout=60s']):
        subprocess.run(command, cwd=tmp, env=env, stdin=subprocess.DEVNULL, timeout=240, check=True)


def main(lab, stage):
    frozen = lab / 'frozen'
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    platform['verify'](frozen, stage)
    scratch = lab / 'companion-lab/services-rediscovery'
    scratch.mkdir(mode=0o700, exist_ok=True)
    graph['private'](graph['path'](scratch))
    check(shutil.disk_usage(scratch).free > 6 * 1024**3, 'low disk')
    with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as name:
        tmp = Path(name)
        (tmp / 'input.json').write_text(json.dumps(request(frozen, stage, out)))
        replay(frozen, tmp)


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit('usage: test.py OWNER_LAB SERVICES_PLATFORM_STAGE')
    main(*map(graph['path'], sys.argv[1:]))
