"""Check frozen ARM64 parser DEX and replay lookup decisions on synthetic records."""
from hashlib import file_digest
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def require(condition):
    if not condition:
        raise ValueError('unexpected platform input or decision')


def pin(path, digest):
    with path.open('rb') as stream:
        require(file_digest(stream, 'sha256').hexdigest() == digest)
    return path


def guest(frozen, out):
    jar = pin(out / 'target/product/tiro/system/framework/framework.jar',
              '5b1b9a3f38f16bbc4d6fbd51fc4f4415b4ed4838c4e3f774624df3fd042506c3')
    dump = pin(frozen / 'prebuilts/sdk/tools/linux/bin/dexdump',
               'cccd6b7473b8715672879672838a8e4cf1dfa8a0f008f432c7deb5c79cdce19d')
    # Stream the large disassembly and retain only the relevant blocks.
    selected = []
    with subprocess.Popen([dump, '-d', jar], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        keep = False
        for line in proc.stdout:
            if line.startswith(b'  Class descriptor'):
                keep = b'/ParsedProviderUtils;' in line or b'/parsing/pkg/PackageImpl;' in line
            if keep or b"'AndroidManifestProvider_singleUser'" in line:
                selected.append(line)
                if not keep:
                    selected.extend(next(proc.stdout) for _ in range(4))
        require(proc.wait() == 0)
    text = b''.join(selected).decode(errors='replace')
    require(re.search(r"'AndroidManifestProvider_singleUser'\n(?:.*\n){3} +value +: 16\n", text))
    parser = text.split("Lcom/android/internal/pm/pkg/component/ParsedProviderUtils;'")[1]
    require(re.search(r'00d1: const/high16 v8, #int 1073741824.*?00d3: const/16 v11, #int 16 .*?'
                      r'00d5: invoke-static \{v8, v11, v6\}, .*?ComponentParseUtils;.flag:.*?'
                      r'00d9: or-int/2addr v7, v8.*?00da: invoke-virtual \{v0, v7\}, .*?;.setFlags:',
                      parser, re.S))
    require(parser.count('ParsedProviderImpl;.setFlags:') == parser.count('or-int/2addr') == 3)
    export = text.split("'markNotActivitiesAsNotExportedIfSingleUser'")[1].split('\n      name ')[0]
    require('ParsedProvider;.getFlags:' in export and export.count(';.setExported:') == 3
            and 'setFlags' not in export)


def method(source, signature):
    pos = source.index('    ' + signature)
    return source[pos:source.index('\n    }', pos) + 6]


def replay(base):
    am = base / 'services/core/java/com/android/server/am'
    core = base / 'core/java/android'
    records = pin(am / 'ProviderMap.java',
                  'd6dace195699ea4759fdd3ca150e42645329c2bb471d2c87c6642b695f1ed9ec').read_text()
    record = pin(am / 'ContentProviderRecord.java',
                 'b8bbfc79991c7604259d7ce4a91c5c9dc585e2e35f22e0275fb26128a5cf1290').read_text()
    helper = pin(am / 'ContentProviderHelper.java',
                 'dec65b94d9669541b29b97099fdaaff3cfe59472075ea0ef65c93aa583ad5b2e').read_text()
    service = pin(am / 'ActivityManagerService.java',
                  '9e555d20e0bb3c79f4f654204f53bcc6e70604f06a8028d2eaf260164ac363a6').read_text()
    users = pin(core / 'os/UserHandle.java',
                '298a40e75588236934e592a643031f68f2f72c4381e60289e4724accfec180ba').read_text()
    activity = pin(core / 'app/ActivityManager.java',
                   '3210de247e2b167a9299432f3e888b3cc7e18d33fc3313211b9caf19787cd4ef').read_text()
    provider = pin(core / 'content/ContentProvider.java',
                   '5f760fb17533f2717dd33a3fc42d39e0393bd53c692438d331d2da89a6b24e09').read_text()
    require(helper.index('resolveContentProvider(name,') < helper.index('boolean singleton = mService.isSingleton(')
            < helper.index('checkAssociationAndPermissionLocked(r, cpi, callingUid, userId, !singleton,'))
    check = method(helper, 'private String checkContentProviderPermission(')
    require(check.index('handleIncomingUser(') < check.index('checkComponentPermission('))
    require('mSingleUser = (info.flags & ProviderInfo.FLAG_SINGLE_USER) != 0;' in provider)
    unlock = method(helper, 'void installEncryptionUnawareProviders(')
    require('catch (RemoteException|SecurityException ignored)' in unlock)
    substitutions = {
        'UNLOCK': unlock[unlock.index('final boolean processMatch ='):
                         unlock.index('final boolean isInstantApp =')],
        'SINGLE': method(helper, 'private boolean isSingletonOrSystemUserOnly('),
        'MAP': records[records.index('    private final HashMap<String, ContentProviderRecord> mSingletonByName'):
                       records.index('    private boolean collectPackageProvidersLocked(')],
        'FALLBACK': helper[helper.index('            if (cpr == null && userId != UserHandle.USER_SYSTEM)'):
                           helper.index('            ProcessRecord dyingProc = null;')],
        'RECORD': method(record, 'public boolean canRunHere('),
        'SERVICE': '\n'.join(method(service, 'boolean ' + name + '(')
                             for name in ['isSingleton', 'isValidSingletonCall', 'isSystemUserOnly']),
        'USER': '\n'.join(method(users, 'public static ' + name) for name in
                         ['boolean isSameApp(', '@UserIdInt int getUserId(', '@AppIdInt int getAppId(']),
        'ACCESS': method(activity, 'public static boolean canAccessUnexportedComponents(') +
                  method(activity, 'public static int checkComponentPermission(String permission, int uid, int deviceId,'),
        'CLIENT': '\n'.join(method(provider, name) for name in (
            'public Uri validateIncomingUri(', 'private void validateIncomingAuthority(',
            'protected final boolean matchesOurAuthorities(', 'public static String getAuthorityWithoutUserId(',
            'public static int getUserIdFromAuthority(String auth, int defaultUserId)',
            'private static boolean deniedAccessSystemUserOnlyProvider(')),
    }
    src = Path(__file__).with_name('Lookup.java.in').read_text()
    for name, body in substitutions.items():
        require(src.count('@' + name + '@') == 1)
        src = src.replace('@' + name + '@', body)
    return src


def main(frozen, out):
    java = pin(frozen / 'prebuilts/jdk/jdk25/linux-x86/bin/java',
               '48880bfbbd7c37c7f89c27eeef9a6d22a8be37e071accf39fafad0f0cec9d968')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.clear()
        os.environ.update(HOME=tmp, TMPDIR=tmp, PATH='/usr/bin:/bin', LC_ALL='C.UTF-8')
        guest(frozen, out)
        src = Path(tmp) / 'Lookup.java'
        src.write_text(replay(frozen / 'frameworks/base'))
        subprocess.run([java, '-Xmx96m', '-XX:ActiveProcessorCount=1', '-XX:+UseSerialGC',
                        '-Djava.io.tmpdir=' + tmp, src], cwd=tmp, check=True, timeout=30,
                       stderr=subprocess.PIPE)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit('test.py FROZEN STOCK_OUT')
    try:
        main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
    except Exception:
        sys.exit('Provider lookup audit failed. Check frozen sources, ARM64 output and host tools.')
