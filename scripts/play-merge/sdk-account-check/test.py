"""Compile on Android 36, then run the compiled library against synthetic host services."""
import argparse
import re
import runpy
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
library = runpy.run_path(str(HERE / 'sources.py'))
identity = runpy.run_path(str(library['IDENTITY'] / 'test.py'))
pin = identity['pinned']


def fixtures(tmp):
    stubs = pin(library['IDENTITY'] / 'Stubs.java.in',
                '7df15131ea1cdea24fa191fd5773cecfad43017ee8d5a95fba2de0b187b0e79e').read_text()
    stubs = stubs.replace('public class Context {', '''public class Context {
    public final android.accounts.AccountManager am = new android.accounts.AccountManager();
    public final android.os.UserManager um = new android.os.UserManager();
    public <T> T getSystemService(Class<T> c) { return c.cast(c.isInstance(am) ? am : um); }''')
    stubs = stubs.replace('public long version;', 'public long version, lastUpdateTime;')
    stubs = stubs.replace('public class PackageManager {', '''public class PackageManager {
    public ServiceInfo s = new ServiceInfo();
    public Runnable afterService;
    public ServiceInfo getServiceInfo(android.content.ComponentName c, int flags) throws NameNotFoundException {
        if (!c.pkg().equals("com.google.android.gms") ||
            !c.cls().equals("com.google.android.gms.auth.account.authenticator.GoogleAccountAuthenticatorService")
            || flags != 128) throw new AssertionError();
        if (s == null) throw new NameNotFoundException();
        if (afterService != null) afterService.run();
        return s;
    }''')
    stubs += '''
public class ServiceInfo {
    public String packageName, name, processName;
    public boolean enabled = true, exported;
    public int flags;
    public ApplicationInfo applicationInfo;
    public android.os.Bundle metaData = new android.os.Bundle();
}
package android.os;
public class UserManager {
    public boolean owner = true, unlocked = true;
    public boolean isSystemUser() { return owner; }
    public boolean isUserUnlocked() { return unlocked; }
}
public class Bundle {
    public int xml = 0x7f19000e;
    public int getInt(String key) {
        if (!key.equals("android.accounts.AccountAuthenticator")) throw new AssertionError();
        return xml;
    }
}
package android.content;
public record ComponentName(String pkg, String cls) {}
package android.accounts;
public class AccountManager {
    public AuthenticatorDescription[] entries;
    public boolean denied;
    public AuthenticatorDescription[] getAuthenticatorTypes() {
        if (denied) throw new SecurityException();
        return entries;
    }
}
public class AuthenticatorDescription {
    public String type, packageName;
    public boolean customTokens = true;
    public AuthenticatorDescription(String t, String p) { type = t; packageName = p; }
}
'''
    for block in re.split('^package ', stubs, flags=re.M)[1:]:
        package, body = block.split(';', 1)
        for decl in re.split('^public ', body, flags=re.M)[1:]:
            path = tmp / (re.match(r'(?:class|record) (\w+)', decl)[1] + '.java')
            path.write_text('package ' + package + ';\npublic ' + decl)
            yield path


def inspect_manifest(sdk, base):
    aapt = pin(sdk / 'tools/linux/bin/aapt2',
               '0f4474300b737e9bf68fcb3cbb3338c958e51899e3be93c6f429b3aae0ca48df')

    def dump(*args):
        return subprocess.check_output([aapt, 'dump', *args, base], text=True)

    manifest = dump('xmltree', '--file', 'AndroidManifest.xml')
    service = manifest.split('E: service (line=7419)')[1].split('E: service (line=7435)')[0]
    resources = dump('resources')
    xml = dump('xmltree', '--file', 'res/G21.xml')
    identity['require'](all(x in service for x in (
        '"com.google.android.gms.auth.account.authenticator.GoogleAccountAuthenticatorService"',
        'enabled(0x0101000e)=true', 'exported(0x01010010)=false',
        'process(0x01010011)=@0x7f150a1a', 'resource(0x01010025)=@0x7f19000e'))
        and service.count('="android.accounts.AccountAuthenticator"') == 2
        and re.search(r'0x7f150a1a string/common_persistent_process\s+\(\) "com.google.android.gms.persistent"', resources)
        and re.search(r'0x7f19000e xml/auth_authenticator\s+\(\) \(file\) res/G21.xml', resources)
        and 'accountType(0x0101028f)="com.google"' in xml and 'customTokens(0x0101033b)=true' in xml,
        'Review Core authenticator declaration')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    parser.add_argument('catalog', type=Path)
    args = parser.parse_args()
    sdk = args.frozen.resolve() / 'prebuilts/sdk'
    android = pin(sdk / '36/public/android.jar',
                  'd9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a')
    signer = pin(sdk / 'tools/linux/lib/apksigner.jar',
                 '9469c60e5e40fc5c44a2f2338509cb6600cdf065e9b50f9fa3ca6c5be5bae6a9')
    manifest = ET.parse(HERE / 'AndroidManifest.xml')
    identity['require']([e.tag for e in manifest.iter()] == ['manifest', 'queries', 'package']
                        and manifest.find('queries/package').attrib ==
                        {'{http://schemas.android.com/apk/res/android}name': 'com.google.android.gms'},
                        'Review app visibility')
    src = library['sources']()
    base = next(identity['bases'](args.catalog.resolve(), src['Snapshot.java']))
    inspect_manifest(sdk, base)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for name, body in src.items():
            (tmp / name).write_text(body)
        javac = ['javac', '-J-Xmx160m', '--release', '17', '-proc:none', '-d', tmp, '-cp']
        subprocess.run([*javac, android, *src], cwd=tmp, check=True)
        cp = f'{tmp}:{signer}'
        (tmp / 'Test.java').write_bytes((HERE / 'Test.java.in').read_bytes())
        subprocess.run([*javac, cp, '-sourcepath', 'none', '-implicit:none', *fixtures(tmp),
                        'Test.java'], cwd=tmp, check=True)
        subprocess.run(['java', '-Xmx160m', '-cp', cp, 'Test', base], cwd=tmp, check=True)


if __name__ == '__main__':
    main()
