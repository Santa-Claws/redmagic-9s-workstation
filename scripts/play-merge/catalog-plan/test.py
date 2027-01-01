"""Historical replay only. Pass catalog, holder, frozen, preview and host tools."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
p = runpy.run_path(str(HERE / 'plan.py'))
trial, cp, require = p['trial'], p['cp'], p['require']
def child_checks(frozen, work, names):
    helper = HERE.parent / 'installer-request'
    pin = p['split']['pin']
    pin(helper / 'test.py', 'e7abd9a1cb2fd395c71b09d8fe779e564918be966df01f05942651ef80427afb')
    pin(helper / 'Fixture.java.in', '1cc34296d6052087d8f939f73705be303d5559425389f1a4bff35ca8cb37374f')
    i = runpy.run_path(str(helper / 'test.py'))
    stock = i['read'](frozen, i['STOCK'])
    template = (helper / 'Fixture.java.in').read_text().split('    /* EXTRACT */')[0]
    template = template[:template.index('    record Identity(')] + template[template.index('    // Values stand'):]
    template = template[:template.index('    static final String OLD')] + template[template.index('    static final String REQUEST'):]
    template = template.replace('Fixture', 'PackageInstallerSession').replace('return 37;', 'return 36;')
    template = template.replace('"com.android.vending"', '"example.ordinary.source"').replace('STORE', 'SOURCE')
    for key, sig in (
        ('ENGINE', 'public boolean canRequestPackageInstalls('),
        ('ENGINE', 'public final boolean isInstallDisabledForPackage('),
        ('OPS', 'public int getPackageTrustedToInstallApps('),
        ('SESSION', 'private int computeUserActionRequirement()'),
        ('SESSION', 'private static boolean checkUserActionRequirement('),
        ('SESSION', 'private boolean sendPendingUserActionIntentIfNeeded('),
        ('SESSION', 'boolean sessionContains(Predicate<PackageInstallerSession>'),
        ('SESSION', 'void setPermissionsResult(boolean accepted)'),
    ):
        template += '\n' + i['method'](stock[i[key]], sig)
    source = work / 'PackageInstallerSession.java'
    source.write_text('import java.util.function.Predicate;\n' + template + (HERE / 'Children.java.in').read_text())
    java = frozen / 'prebuilts/jdk/jdk21/linux-x86/bin/java'
    subprocess.run([java, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                    '-Djava.io.tmpdir=' + str(work), '-cp', work, source, *names],
                   env={'LANG': 'C.UTF-8'}, cwd=work, check=True, timeout=45)


def reject(fn, *args):
    try:
        fn(*args)
    except (ValueError, OSError):
        return
    raise AssertionError('Unexpected acceptance')


def tests(catalog, holder, frozen, preview, tools):
    with TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        state = work / 'state'
        stamp = trial['index']['FIRST_TIME']
        checkpoint = cp['record'](state, (catalog / 'build.gradle.kts').read_bytes(),
                                  (catalog / 'metadata.1.0.sjson').read_bytes(), now=stamp,
                                  max_age=1, bootstrap=True)
        inputs = (catalog, holder, frozen, preview, tools, state)
        reject(p['rehearse'], *inputs, stamp + 2, 1)
        require(p['rehearse'](*inputs, stamp, 1) == p['RECEIPT'], 'Receipt changed')
        with redirect_stdout(StringIO()):
            row = trial['authenticate'](catalog, stamp)
        plan = p['manifest'](row, checkpoint)
        require(plan['parentPayloadBytes'] == 0 and len(plan['children']) == 2, 'Parent')
        for child, count in zip(plan['children'], (12, 7), strict=True):
            require(len(child['full']) == count and child['full'][0][0] == 'base.apk', 'Full set')
            print(child['package'], count, 'files,', child['bytes'], 'bytes')
        reject(p['manifest'], row, (stamp + 1, checkpoint[1]))
        reject(p['manifest'], row, (stamp, '0' * 64))
        for name in trial['NAMES']:
            for key, value in [('signer', '0' * 64), ('version', 1), ('files', {})]:
                altered = deepcopy(row)
                altered['packages'][name][key] = value
                reject(p['manifest'], altered, checkpoint)
        # Real input consumption against the signed digest after the original audit.
        key = 'split_config.en.apk'
        pkg = row['packages'][p['STORE']]
        data = (catalog / p['STORE'] / str(pkg['version']) / key).read_bytes()
        item = work / key
        for bad in (data[:-1], data + b'!', bytes([data[0] ^ 1]) + data[1:]):
            item.write_bytes(bad)
            reject(p['consume'], item, pkg['files'][key])
        item.unlink()
        item.symlink_to(catalog / p['STORE'] / str(pkg['version']) / key)
        reject(p['consume'], item, pkg['files'][key])
        print('16 negative controls passed. Historical evidence', p['RECEIPT'], flush=True)
        child_checks(frozen, work, [child['package'] for child in plan['children']])
        print('BLOCKED for initial install and updates. No session created.')


if __name__ == '__main__':
    tests(*(Path(v).absolute() for v in sys.argv[1:]))
