"""Offline host diagnostic. No app packaging, signing, service registration or execution."""
from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
PKG = Path('app/grapheneos/gmscompat')


def check(ok, why):
    if not ok:
        raise SystemExit(why)


def pinned(path, pin):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == pin, f'changed input {path.name}')
    return data


def pins(file, pin):
    for line in pinned(HERE / file, pin).decode().splitlines():
        digest, name = line.split('  ')
        yield Path(name), digest


def prepare(lab, build, scratch):
    verify_py = HERE.parent/'sdk-joint/overlay.py'
    pinned(verify_py, 'e8385332537c3c2bfc10bb59cf7d84666333aba313828cfcd30d1600506cf45c')
    verify = runpy.run_path(str(verify_py))['verify']
    verify(build / 'tree', 127, '21a56f023ff10bfc3972936049209277b56cf3d0a81fcca807a2905e47f1c32f')
    verify(build / 'classes', 885, '852ca5a184f765b73b503653369c2ab9c619cb276458118b9855cabac6dd4989')
    verify(build / 'base', 1, '78717056fb3195790dd9fee90a624be7e09a9d3bcad4d5443b21986f77d2a059')

    roots = {'out': lab.parent/'sources/lineage-23.2/out', 'frozen': lab/'frozen'}
    inputs = {}
    for name, pin in pins('tools.sha256', 'd1de52e2529d2fef539df80b2321be8d13ab8b24bfd7d3926624ee39067fdf1b'):
        path = roots[name.parts[0]].joinpath(*name.parts[1:])
        pinned(path, pin)
        key = 'turbine' if path.parent.name == 'turbine-combined' else path.name
        check(key not in inputs, 'duplicate tool')
        inputs[key] = path

    for name, pin in pins('source.sha256', '2578eea40dbcb7bc0647d927598fab60ebe4e760c0369ba37a8a4bb6b81deaa9'):
        name.parent.mkdir(parents=True, exist_ok=True)
        name.write_bytes(pinned(scratch/'cache'/name, pin))
    provider = Path('RedirectedContentProvider.java')
    provider.write_bytes(pinned(scratch/provider, 'e2e5f4e639971025b7e3f6bb1d8eb8d77fa4729d157cc5e178bfc41bdb3df3a8'))
    check('private void validateIncomingAuthority(String authority)' in inputs['ContentProvider.java'].read_text(),
          'changed authority visibility')

    dep_py = HERE.parent/'deps.py'
    pinned(dep_py, '89ab2d6ed6960f1cbdf9a8c94b25fb24756c1440c085b0d7ffefe54b93d328d0')
    graph = runpy.run_path(str(dep_py))
    libraries = Path('Android.bp').read_text().split('static_libs: [')[1].split(']')[0]
    check(set(re.findall('"([^"]+)"', libraries)) ==
          set(graph['ROOTS']) | {'appsearch_flags_java_exported_lib'}, '1011 libraries changed')
    base = (roots['out']/'soong/.intermediates').resolve()
    digest = sha256()
    jars, resources = [], []
    for dep in graph['resolve'](base):
        digest.update(str(dep.relative_to(base)).encode()+b'\0'+sha256(dep.read_bytes()).digest())
        (jars if dep.suffix == '.jar' else resources).append(dep)
    check(digest.hexdigest() == '8b4990bdbfcf6ba556a385bf2c260e429025254265c53c4f2f37b882f1d82732',
          'changed Soong inputs or order')
    for jar in jars + [inputs[key] for key in ('framework.jar', 'turbine', 'framework-configinfrastructure.jar')]:
        with ZipFile(jar) as archive:
            check(not any(n.startswith(('app/grapheneos/gmscompat/', 'com/android/internal/gmscompat/',
                                        'android/app/compat/gms/')) for n in archive.namelist()),
                  'shadow app or framework class')
    check((len(jars), len(resources)) == (154, 66), 'dependency count')
    return inputs, jars, resources


def adapt(root):
    operations = (
        ('BinderClientOfGmsCore2Gca.kt', ['android.ext.SettingsIntents', 'android.ext.settings.app.AswBlockPlayIntegrityApi'],
         '        val TAG = "showPlayIntegrityNotification"'),
        ('BinderGms2Gca.kt', ['android.ext.LogViewerApp'], '        val stackTrace = aer.crashInfo?.stackTrace'),
        ('configui/BaseGosConfigFragment.kt', [], '        val userId = android.os.Process.myUserHandle().identifier'))
    for name, imports, anchor in operations:
        file = root / name
        text = file.read_text()
        for item in imports:
            text = text.replace('import ' + item + '\n', '')
        offset = text.index('    private fun updatePackageFlag(') if name.startswith('configui') else 0
        if name == 'BinderGms2Gca.kt':
            offset = text.index('    fun showGmsCrashNotification(')
        start = text.index(anchor, offset)
        end = text.index('\n    }', start)
        file.write_text(text[:start] + '        throw UnsupportedOperationException("unavailable in host diagnostic")' + text[end:])


def compile_app(build, t, jars, resources):
    tmp = Path.cwd()
    jdk = t['javac'].parents[1]
    env = dict(HOME=str(tmp), TMPDIR=str(tmp), JAVA_HOME=str(jdk),
               PATH=f'{jdk}/bin:/usr/bin:/bin', LANG='C.UTF-8')

    def run(*args, negative=False):
        result = subprocess.run(args, env=env, timeout=180, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        check(result.returncode == int(negative), f'{Path(args[0]).name} unexpected status\n{result.stdout[:1600]}')
        return result.stdout

    def paths(file, values):
        Path(file).write_text(''.join(f'{v}\n' for v in values))
        return '@'+file

    Path('gen').mkdir()
    aidls = sorted(Path('src').rglob('*.aidl'))
    check(len(aidls) == 24 and len(list(Path('res').rglob('*.xml'))) == 15, 'resources or AIDL count')
    run(t['aidl'], '--lang=java', '-Isrc', '-p'+str(t['framework.aidl']), '-ogen', *aidls)
    run(t['aconfig'], 'create-java-lib', '--mode', 'exported', '--cache', t['aconfig-cache.pb'], '--out', 'gen')
    # Resource symbols only. Never feed component or permission declarations to the linker.
    header = Path('AndroidManifest.xml').read_text().split('\n>\n')[0]
    check('<application' not in header and '<uses-' not in header, 'unexpected manifest')
    Path('header.xml').write_text(header+'\n>\n</manifest>\n')
    run(t['aapt2'], 'compile', '--dir', 'res', '-o', 'res.zip')
    run(t['aapt2'], 'link', '-I', t['package-res.apk'], '--auto-add-overlay', '--no-static-lib-packages',
        '--java', 'gen', '--manifest', 'header.xml', '--min-sdk-version', '36', '--target-sdk-version',
        '36', '-o', 'symbols.zip', '-R', paths('resources', resources), '-R', 'res.zip')

    java = sorted(Path('src').rglob('*.java'))
    kt = sorted(Path('src').rglob('*.kt'))
    check((len(java), len(kt)) == (30, 24), 'source count')
    java.extend(sorted(p for p in Path('gen').rglob('*.java') if p.name != 'R.java'))
    java.append(Path('gen')/PKG/'R.java')
    java.extend(p for p in t.values() if p.parent.name == 'safeparcel')
    args = ['-J-Xmx1050m', '-J-XX:ActiveProcessorCount=3', '-J-XX:-UsePerfData', '-J-Djava.io.tmpdir='+str(tmp)]
    cp = [build/'classes', t['framework.jar'], t['framework-configinfrastructure.jar']]
    std = t['kotlin-stdlib.jar']
    kotlinc = [t['kotlinc'], *args, '-jvm-target', '17', '-no-jdk', '-no-reflect', '-no-stdlib',
               '-Xplugin='+str(t['kotlinx-serialization-compiler-plugin.jar']), '-cp',
               ':'.join(map(str, [*cp, *jars, std, t['android.jar']])), paths('src.list', java), paths('kt.list', kt)]
    errors = run(*kotlinc, '-d', 'raw', negative=True)
    missing = ['SettingsIntents']*3 + ['settings', 'AswBlockPlayIntegrityApi'] + ['LogViewerApp']*3 \
        + ['updatePermissionStateAndInvalidateCache']
    check(errors.count('error:') == 9 and
          sorted(re.findall("error: unresolved reference '([^']+)'", errors)) == sorted(missing), errors[:1400])
    adapt(Path('src')/PKG)
    run(*kotlinc, '-d', 'kotlin')
    javac = [t['javac'], *args, '-source', '17', '-target', '17', '-XDstringConcat=inline',
             '--system', t['modules'].parents[1], '--patch-module', 'java.base='+str(build/'base'),
             '-sourcepath', '', '-cp', ':'.join(map(str, ['kotlin', std, *cp, t['turbine'], *jars]))]
    provider = Path('src')/PKG/'GservicesProvider.java'
    err = run(*javac, '-proc:none', '-d', 'missing', provider, negative=True)
    check('class RedirectedContentProvider' in err, err[:600])
    err = run(*javac, '-proc:none', '-d', 'control', provider, 'RedirectedContentProvider.java', negative=True)
    check(err.count('error:') == 1 and
          'RedirectedContentProvider.java:103: error: method does not override' in err, err[:600])
    java.remove(provider)
    run(*javac, '-processorpath', t['safeparcel-annotation-processor.jar'], '-processor',
        'android.app.appsearch.safeparcel.SafeParcelProcessor', '-s', 'creators', '-d', 'classes',
        paths('reduced.list', java))
    check([len(list(Path(d).rglob(p))) for d, p in
           [('kotlin', '*.class'), ('classes', '*.class'), ('creators', '*.java')]] == [65, 132, 15],
          'output census')
    for service, binder in [('GmsCompatService', 'BinderGms2Gca'), ('GmsClientCompatService', 'BinderClientOfGmsCore2Gca')]:
        cls = Path('classes')/PKG/(service+'.class')
        check(binder.encode() in cls.read_bytes(), 'unexpected service implementation')
    for name, method in [('BinderGms2Gca', 'showGmsCrashNotification'),
                         ('BinderClientOfGmsCore2Gca', 'showPlayIntegrityNotification'),
                         ('configui/BaseGosConfigFragment', 'updatePackageFlag')]:
        dis = run(t['javap'], '-p', '-c', Path('kotlin')/PKG/(name+'.class'))
        body = dis.split(' '+method+'(', 1)[1].split('\n\n', 1)[0]
        check('UnsupportedOperationException' in body and body.rstrip().endswith('athrow'), method)
        if method == 'showPlayIntegrityNotification':
            check(all(x in body for x in ('getPackageUid', 'getCallingUid', 'SecurityException')), 'caller check')
    print('Pinned 1011 control rejected (9 Kotlin errors, absent provider parent, private authority check).')
    print('Reduced diagnostic passed with 65 Kotlin classes, 132 Java classes and 15 generated creators.')


def main(lab, build):
    scratch = lab/'companion-lab/services-bundle-app'
    os.umask(0o077)
    check(not scratch.is_symlink() and scratch.stat().st_mode & 0o777 == 0o700, 'expected private scratch')
    with tempfile.TemporaryDirectory(dir=scratch) as out:
        os.chdir(out)
        try:
            compile_app(build, *prepare(lab, build, scratch))
        finally:
            os.chdir(scratch)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('usage: python3 -IB test.py OWNER_LAB SERVICES_BUNDLE_BUILD')
    main(*(Path(value).resolve(strict=True) for value in sys.argv[1:]))
