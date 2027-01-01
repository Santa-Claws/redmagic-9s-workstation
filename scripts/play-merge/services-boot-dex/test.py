"""Replay the pinned framework-minus-apex D8 edge without running Ninja or a wrapper."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import shutil
import struct
import sys
import tempfile
from zipfile import ZipFile
import zlib

helper = Path(__file__).resolve().parents[1] / 'services-boot/test.py'
if sha256(helper.read_bytes()).hexdigest() != '58c8e059e39399eb7f1ec5f0ae3670ea2ed866704f37a2474f599c85964ec6d1':
    raise ValueError('review services-boot')
boot = runpy.run_path(str(helper))
check, pinned, graph, g = (boot[k] for k in ('check', 'pinned', 'graph', 'g'))
BASE = boot['BASE'].removesuffix('javac/')
CANDIDATE = '21d072843f31c0877d733abc44ae84a983d788c9d334c5daa14a62f3054e8303'
ORIGINAL = 'd8b940f00ad8292fe28d6f11438b59c350668559b5690b7f6fb25f33b8ab4427'


def libraries(out):
    pinned(out, 'soong/build.lineage_tiro.ninja', '8a9cb19cd13c01481456d313ebe31ba1bfed4d3d96fa23a65c7928fc66554bae')
    ninja = pinned(out, 'soong/build.lineage_tiro.5.ninja',
                   'c69aef3872177261da2d74d22e9cb3d2c711b3a4154c71d68993a37f27416699')
    with ninja.open() as fp:
        for line in fp:
            if line.strip() == BASE + 'dex/framework.jar: $':
                break
        check(next(fp).strip() == 'g.java.d8 $' and
              next(fp).strip() == BASE + 'jarjar/framework.jar $' and next(fp).strip() == '| $', 'D8 rule')
        names = [next(fp).split()[0] for _ in range(13)]
        args = next(row for row in fp if row.startswith('    d8Flags = ')).split()[2:]
        check(args[:4] == ['-JDcom.android.tools.r8.enableListIterationRewriting=1',
                           '--min-api', '36', '--android-platform-build'] and
              args[4::2] == ['--lib'] * 13 and args[5::2] == names, 'D8 flags')
        check(next(fp).strip() == 'mergeZipsFlags =' and next(fp).strip() == 'outDir = ' + BASE + 'dex'
              and next(fp).strip() == 'zipFlags = --ignore_missing_files --quiet -L 0', 'DEX packaging')
    result = []
    digest = sha256()
    for name in names:
        path = out.parent / name
        check(path.resolve(strict=True) == path and path.is_relative_to(out), 'D8 library')
        digest.update(name.encode() + b'\n' + sha256(path.read_bytes()).digest())
        result.extend(['--lib', path])
    check(digest.hexdigest() == '3358d0636a851d115861c658da8c93e60581fda87d210350c23eeb6b2ab75883', 'library bytes')
    return result


def build(frozen, out, folder, jar, libs):
    java = pinned(frozen, g['JDK'] + 'java', 'cfa21aeadd00925925c9e1287f5c08f3e04ee7f26a9e23d9dbfb16149153d842')
    tool = pinned(out, 'host/linux-x86/framework/d8.jar',
                  'a57e21de93a986056f4f3cfa185b4e0afe82e2ee5f57ef7737d7cf3bbc299dfc')
    soong_zip = pinned(out, 'host/linux-x86/bin/soong_zip',
                      '61509c29be61242916c347f977d8a1345fecde363b0b55275e380a1a1d84b6ec')
    merge = pinned(out, 'host/linux-x86/bin/merge_zips',
                   'a56e7f5fa508af92e91da0ce2674f70b4cb73fcf28ba1b3e4e3ba186739300a6')
    g['budget'](folder)
    tmp = folder / 'dex'
    tmp.mkdir()
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C.UTF-8', HOME=str(folder), TMPDIR=str(folder))
    g['invoke']([java, *g['vm'](folder, 4096), '-XX:+TieredCompilation', '-XX:TieredStopAtLevel=1',
                 '-Dcom.android.tools.r8.emitRecordAnnotationsInDex',
                 '-Dcom.android.tools.r8.emitPermittedSubclassesAnnotationsInDex',
                 '-Dcom.android.tools.r8.enableListIterationRewriting=1',
                 '-cp', tool, 'com.android.tools.r8wrappers.D8Wrapper', '--min-api', '36', '--android-platform-build',
                 *libs, '--output', tmp, '--no-dex-input-jar', jar], folder, env)
    raw, result = tmp / 'classes.dex.jar', folder / 'framework.jar'
    g['invoke']([soong_zip, '--ignore_missing_files', '--quiet', '-L', '0', '-o', raw,
                 '-C', tmp, '-f', tmp / 'classes*.dex'], folder, env)
    g['invoke']([merge, '-D', '-stripFile', '**/*.class', result, raw, jar], folder, env)
    shutil.rmtree(tmp)
    return result


def descriptors(data):
    """Read class definitions and ID pressures from an authenticated DEX 039 input."""
    def word(offset):
        return struct.unpack_from('<I', data, offset)[0]

    header = struct.unpack_from('<20I', data, 32)
    check(data[:8] == b'dex\n039\0' and header[:3] == (len(data), 112, 0x12345678)
          and zlib.adler32(data[12:]) == word(8), 'DEX header')
    sizes = header[8:17:2]  # type, proto, field, method, class definition
    check(max(sizes[:2]) <= 65535 and max(sizes[2:4]) <= 65536 and sizes[4] <= sizes[0], 'DEX ID count')
    result = set()
    for i in range(header[16]):
        index = word(header[17] + 32 * i)
        check(index < header[8], 'class type')
        string = word(header[9] + 4 * index)
        check(string < header[6], 'descriptor index')
        pos = word(header[7] + 4 * string)
        for j in range(5):
            if data[pos + j] < 128:
                pos += j + 1
                break
        end = data.index(0, pos)
        check(data[pos] == 76 and data[end - 1] == 59, 'descriptor syntax')
        result.add(data[pos:end])
    check(len(result) == header[16], 'duplicate class')
    return result, sizes


def inventory(path):
    names, entries = set(), {}
    with ZipFile(path) as z:
        check(len(z.namelist()) == len(set(z.namelist())), 'duplicate entry')
        dex = [n for n in z.namelist() if n.endswith('.dex')]
        check(dex == ['classes.dex', *[f'classes{i}.dex' for i in range(2, 7)]], 'DEX layout')
        for name in dex:
            part, sizes = descriptors(z.read(name))
            print(name, *sizes, 'method slots remaining', 65536 - sizes[3])
            check(not part & names, 'cross-DEX class collision')
            names.update(part)
        for n in set(z.namelist()) - set(dex):
            check(not n.endswith('.class'), 'unstripped class')
            entries[n] = sha256(z.read(n)).digest()
    print('class definitions', len(names), 'other entries', len(entries))
    return names, entries


def main(lab, prior, profile=None):
    frozen = lab / 'frozen'
    graph['snapshot'](frozen, Path('/proc/self/mountinfo').read_text())
    out = (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True)
    scratch = lab / 'companion-lab/services-boot-dex'
    check(os.getuid() == os.geteuid() != 0 and prior.parent == scratch.parent / 'services-boot', 'lab inputs')
    check(not (out.is_relative_to(scratch) or scratch.is_relative_to(out)), 'overlap')
    scratch.mkdir(mode=0o700, exist_ok=True)
    for d in [scratch, prior]:
        graph['path'](d)
        graph['private'](d)
    jar = pinned(prior, 'framework.jar', profile['jar'] if profile is not None else CANDIDATE)
    base = out / BASE[4:]
    stock = pinned(base, 'jarjar/framework.jar', '39e7c9da0e99f48a1dbf9596e431d6747e9530c76cd85d586ed8ffff1b8cf00e')
    pinned(base, 'dex/framework.jar', ORIGINAL)
    libs = libraries(out)
    print('DEX name, type IDs, prototype IDs, field IDs, method IDs, class definitions')
    for before, name in ((stock, 'stock'), (jar, 'disabled')):
        with tempfile.TemporaryDirectory(dir=scratch, prefix='check.') as folder:
            result = build(frozen, out, Path(folder), before, libs)
            print(name, g['digest'](result))
            classes, resources = inventory(result)
            with ZipFile(before) as z:
                inputs = {b'L' + n[:-6].encode() + b';' for n in z.namelist() if n.endswith('.class')}
            check(inputs <= classes, 'lost class definitions from JAR')
            if name == 'stock':
                check(g['digest'](result) == ORIGINAL, 'stock DEX bytes')
                original, entries, compiled = classes, resources, inputs
            else:
                check(resources == entries, 'changed resources')
                check(original <= classes and compiled <= inputs, 'removed classes')
                extra = classes - original
                check(len(extra) == 142 and extra & inputs == inputs - compiled and len(extra - inputs) == 42,
                      'compiler-generated class delta')
                pin = '7840289de2a2efa89fea84eb75d09ea804614ea6ffb13a433ce1302ab99e3bce'
                check(g['digest'](result) == (profile['dex'] if profile is not None else pin), 'candidate DEX bytes')
                target = Path(tempfile.mkdtemp(dir=scratch, prefix='passed.'))
                result.rename(target / 'framework.jar')
                print(target.name)
                return target


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('test.py OWNER_LAB SERVICES_BOOT_RUN')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
