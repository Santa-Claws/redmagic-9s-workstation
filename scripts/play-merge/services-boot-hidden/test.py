"""Rebuild monolithic hidden-API policy and encode the complete platform framework DEX."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import shutil
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def helper(name, digest):
    path = ROOT / name
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError('review ' + name)
    return run_path(str(path))


dex = helper('services-boot-dex/test.py', '6addf13030895684385be760ce1e7c03c576be4ce0982c9cbb5267b8b5cf15d6')
replay = helper('sdk-joint-dex/replay.py', 'b6acaba99b369500d3884405cdcd77cf03f15a7a5769c10e07d3e66a0df7c0d4')
api = helper('services-bundle-api/test.py', '480118d8f6a4cda19c18640278c4920a159fe654db6f8306db35fa0f6ba965f7')
art = helper('services-boot-hidden/check.py', 'c9b548ed33658f042174e4250ed425205088989f5f0638dab7ce7841d6d7ace2')
refs = helper('sdk-joint-dex/references.py', 'fe123af58054ddbf100744233dddb86262be8c2ba311707549ff5e4ca4e56ef5')
audit, execute = replay['audit'], replay['execute']
graph, check, pinned = (dex[k] for k in ('graph', 'check', 'pinned'))
BASE = dex['BASE']
STUBS = 'soong/hiddenapi/hiddenapi-stub-flags.txt'
ALIGNED = 'a45d08165f4e7d2461d6ba4280b3585328869e85741832f16029712cb7b037b9'
RAW = '19acdcffdaa8c7981094b32319a90482155353b23127fdd5154f5f9ab9a44770'
FINAL = '5b1b9a3f38f16bbc4d6fbd51fc4f4415b4ed4838c4e3f774624df3fd042506c3'


def annotations(work, frozen, out, impl):
    # Rerun the complete CSV edge against freshly generated stub flags. Policy reuses the
    # pinned original annotation file, so require byte identity before permitting encode.
    block = replay['block'](out, 8, *list(audit.BLOCKS.items())[-1])
    names = [n[4:] for n in block.split() if n.startswith('out/') and n.endswith('.jar')]
    check(len(names) == 9 and names[0] == BASE[4:] + 'jarjar/framework.jar' and
          audit.aggregate(out, names) == '2a1cd52bcac544551462ff1676fcaea84d46aa20773c1ecf394248041c42dfb4',
          'class input jars')
    java = pinned(frozen, dex['g']['JDK'] + 'java',
                  'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    tool = pinned(out, 'host/linux-x86/framework/class2nonsdklist.jar',
                  'ddc655d44dfedd51f940d5d9ca6fa4bec11f99107cf59a504de3c733b96a7bbd')
    execute(work, java, *dex['g']['vm'](work, 1800), '-jar', tool, '--stub-api-flags', work / 'stubs',
            impl, *(out / n for n in names[1:]), '--write-flags-csv', work / 'annotations')
    print('annotations', audit.digest(work / 'annotations'))
    check(audit.digest(work / 'annotations') == audit.STOCK[audit.ANNOTATIONS], 'annotation flags changed')


def encode(work, out, aligned):
    tool = pinned(out, 'host/linux-x86/bin/hiddenapi',
                  '37b757b83118788f5e836d821b19cebc750fd063d47b37b92550cc2bc837e797')
    pack = pinned(out, 'host/linux-x86/bin/soong_zip',
                  '61509c29be61242916c347f977d8a1345fecde363b0b55275e380a1a1d84b6ec')
    merge = pinned(out, 'host/linux-x86/bin/merge_zips',
                   'a56e7f5fa508af92e91da0ce2674f70b4cb73fcf28ba1b3e4e3ba186739300a6')
    src, dst = work / 'changed-framework', work / 'encoded'
    src.mkdir()
    dst.mkdir()
    args = []
    with ZipFile(aligned) as z:
        for n in ['classes.dex', *[f'classes{i}.dex' for i in range(2, 7)]]:
            (src / n).write_bytes(z.read(n))
            args.extend(['--input-dex=' + str(src / n), '--output-dex=' + str(dst / n)])
    execute(work, tool, 'encode', '--api-flags=' + str(work / 'flags'), *args)
    bundle, raw = work / 'dex.jar', work / 'unaligned.jar'
    execute(work, pack, '-L', '0', '-o', bundle, '-C', dst, '-f', dst / 'classes*.dex')
    execute(work, merge, '-j', '-D', '-zipToNotStrip', bundle, '-stripFile', 'classes*.dex',
            '-stripFile', '**/*.uau', raw, bundle, aligned)
    return raw


def trial(work, frozen, out, jar, impl, stock, profile=None):
    align = pinned(out, 'host/linux-x86/bin/zipalign',
                   '5bd0a7ac65cb4901058d9aaa49e88b905010338964c4e2ae00afdb39e5d8f2f8')
    aligned = work / 'aligned.jar'
    execute(work, align, '-p', '4', jar, aligned)
    print('aligned', audit.digest(aligned))
    aligned_pin = ALIGNED if stock else 'ffb12eba7527e1d61ba0e5cafafb438b0d75a3400834942b79afd40ffa4f1c94'
    if profile is not None:
        check(not stock, 'cannot override stock checks')
        aligned_pin = profile['aligned']
    check(audit.digest(aligned) == aligned_pin, 'DEX alignment')
    replay['policy'](work, out, frozen, {BASE + 'aligned/framework.jar': aligned})
    print('stubs', audit.digest(work / 'stubs'), 'flags', audit.digest(work / 'flags'))
    stub_pin = audit.STOCK[STUBS] if stock else '6016df012c870e3c8dc9898881393c76c9094979a296d57e9d066ef05de3c446'
    flags_pin = audit.STOCK[audit.FLAGS] if stock else 'e84c59bc8a773d6f6d6aaa0519e2b8e8e9a617ccd61cc07855640d53374c438a'
    if profile is not None:
        stub_pin, flags_pin = profile['stubs'], profile['flags']
    check(audit.digest(work / 'stubs') == stub_pin and audit.digest(work / 'flags') == flags_pin,
          'policy drift')
    annotations(work, frozen, out, impl)
    raw = encode(work, out, aligned)
    final = work / 'framework.jar'
    execute(work, align, '-p', '4', raw, final)
    execute(work, align, '-c', '-p', '4', final)
    print('raw', audit.digest(raw), 'final', audit.digest(final))
    raw_pin = RAW if stock else '3027a8b694ec2ce7eca274cc5539ac5c2d7bb605da0b1704657f7e17435e0d2c'
    final_pin = FINAL if stock else '4e4c66686ab1efdfdec93bbc973daa5e5d4f2a9f87bbc5989eff9872583618f0'
    if profile is not None:
        raw_pin, final_pin = profile['raw'], profile['final']
    check(audit.digest(raw) == raw_pin and audit.digest(final) == final_pin, 'hidden API rewrite')
    added = {} if stock else api['difference'](out / audit.FLAGS, work / 'flags')
    labels = dict(api['rows'](work / 'flags'))
    art['verify'](final, labels, added, refs['dex'])
    if stock:
        return
    pin = 'c3b9435336191b3ff0de130284aac88d9983a7ef172fb2174897f9895adeb2bc'
    total, blocked = 1329, 1195
    if profile is not None:
        pin, total, blocked = profile['dexset'], profile['total'], profile['blocked']
    components, counts = api['inspect'](frozen, out, work, flags_pin, pin)
    check(counts.total() == total and counts['blocked'] == blocked and components == {
        'Lcom/android/internal/gmscompat/GmcBinderDefs$BinderDefStateListener;',
        'Lcom/android/internal/gmscompat/PlayStoreHooks$InternalBroadcastReceiver;'}, 'surface drift')
    boot, _ = audit.graph(out)
    refs['compare']({n: out / n[4:] for n in boot}, {BASE + 'aligned/framework.jar': final},
                    dict(api['rows'](out / audit.FLAGS)), labels)


def main(lab, boot, prior, profile=None):
    frozen = lab / 'frozen'
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    root = lab / 'companion-lab'
    scratch = root / 'services-boot-hidden'
    check(os.getuid() == os.geteuid() != 0 and boot.parent == root / 'services-boot'
          and prior.parent == root / 'services-boot-dex', 'lab inputs')
    check(not (out.is_relative_to(scratch) or scratch.is_relative_to(out)), 'overlap')
    scratch.mkdir(mode=0o700, exist_ok=True)
    for d in (scratch, boot, prior):
        graph['path'](d)
        graph['private'](d)
    base = out / BASE[4:]
    old = pinned(base, 'dex/framework.jar', dex['ORIGINAL'])
    before = pinned(base, 'jarjar/framework.jar', '39e7c9da0e99f48a1dbf9596e431d6747e9530c76cd85d586ed8ffff1b8cf00e')
    pin = '7840289de2a2efa89fea84eb75d09ea804614ea6ffb13a433ce1302ab99e3bce'
    new = pinned(prior, 'framework.jar', profile['dex'] if profile is not None else pin)
    after = pinned(boot, 'framework.jar', profile['jar'] if profile is not None else dex['CANDIDATE'])
    pinned(base, 'aligned/framework.jar', ALIGNED)
    pinned(base, 'hiddenapi/unaligned/framework.jar', RAW)
    pinned(base, 'hiddenapi/framework.jar', FINAL)
    pinned(frozen, 'art/libartbase/base/hiddenapi_flags.h',
           '18c35bea97719b21d9bf40b23b81352a74e5c81e79d44d4c7fd0002feacfd802')
    pinned(frozen, 'art/tools/hiddenapi/hiddenapi.cc',
           '94e40cf9ab5a812d281bd76029bcd95f9c3fda1fcc61c224b69cfbb85ab865d3')
    dex['libraries'](out)
    audit.baseline(out, frozen)
    for jar, impl in [(old, before), (new, after)]:
        available = int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])
        check(shutil.disk_usage(scratch).free > 6 * 1024**3 and available > 8 * 1024**2,
              'need 6 GiB free storage and 8 GiB available memory')
        with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as tmp:
            work = Path(tmp)
            trial(work, frozen, out, jar, impl, jar == old, profile if jar == new else None)
            if jar == new:
                target = Path(tempfile.mkdtemp(dir=scratch, prefix='passed.'))
                for item in ('framework.jar', 'flags'):
                    (work / item).rename(target / item)
                print('private result', target.name)
                return target


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('test.py OWNER_LAB SERVICES_BOOT_RUN SERVICES_BOOT_DEX_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
