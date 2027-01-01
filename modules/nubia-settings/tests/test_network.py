"""Run with Python 3 and a JDK. A staged Settings path enables integration checks."""

from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


MODULE = Path(__file__).resolve().parents[1]
DATA = Path('src/com/android/settings/datausage')
ANDROID = '{http://schemas.android.com/apk/res/android}'
SETTINGS = '{http://schemas.android.com/apk/res-auto}'


def check_policy():
    # Model only the R constants used by the actual Java decision function.
    values = ET.parse(MODULE/'res/values/tiro_network.xml')
    ids = {node.attrib['name']: i for i, node in enumerate(values.iter('string'), 1)}
    assert len(ids) == len(values.findall('string'))
    # Bits, low to high, represent Wi-Fi, VPN and cellular rejection.
    modes = ['default', 'custom', 'no_vpn', 'no_vpn',
             'custom', 'require_vpn', 'no_vpn', 'transports_off']
    retained = ['blocked', 'blocked_mobile_vpn', 'blocked_wifi_mobile', 'blocked_mobile',
                'blocked_wifi_vpn', 'blocked_require_vpn', 'blocked_wifi', 'blocked_transports_off']
    expected = ['no_permission'] * 16 + modes + retained
    strings = {node.attrib['name']: node.text for node in values.iter('string')}
    assert strings['tiro_net_shared'].count('%1$s') == 1
    assert 'Turning it on' not in strings['tiro_net_no_permission']
    for mask, mode in enumerate(retained):
        summary = strings['tiro_net_' + mode]
        assert summary.startswith('Network access is off. Turning it on ')
        if mask == 5:
            for key in ('tiro_net_require_vpn', 'tiro_net_blocked_require_vpn'):
                assert 'VPN' in strings[key] and 'by policy' in strings[key]
                assert 'local devices or VPN peers are unverified' in strings[key]
        elif mask == 7:
            assert 'leaves Wi-Fi, mobile data and VPN off' in summary
            assert 'Ethernet may allow direct traffic' in summary
        else:
            assert 'The app could connect directly' in summary
            enabled, disabled = summary.removeprefix('Network access is off. ').split('. ', 1)
            for bit, name in enumerate(('Wi-Fi', 'VPN', 'mobile data')):
                assert (name in enabled) == (mask & (1 << bit) == 0)
                assert (name.lower() in disabled.lower()) == (mask & (1 << bit) != 0)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        constants = ''.join(f'public static final int {key} = {value};\n'
                            for key, value in ids.items())
        (out/'R.java').write_text('package com.android.settings;\n'
            'public class R { public static class string {\n' + constants + '} }\n')
        (out/'Check.java').write_text('''
package com.android.settings.datausage;
public class Check {
    public static void main(String[] args) {
        for (int i = 0; i < 32; ++i) {
            int actual = TiroNetworkPolicy.describe((i & 16) != 0, (i & 8) != 0,
                    (i & 4) != 0, (i & 2) != 0, (i & 1) != 0);
            if (actual != Integer.parseInt(args[i])) {
                throw new AssertionError("Policy mismatch at input " + i);
            }
        }
    }
}
''')
        subprocess.run(['javac', '-d', out, out/'R.java', out/'Check.java',
                        MODULE/DATA/'TiroNetworkPolicy.java'], check=True)
        subprocess.run(['java', '-cp', out, 'com.android.settings.datausage.Check',
                        *(str(ids['tiro_net_' + mode]) for mode in expected)], check=True)
    print('Passed 32 policy combinations.')


def check_integration(original, staged):
    def read_xml(root):
        return ET.parse(root/'res/xml/app_data_usage.xml')

    def switches(tree):
        return [node.attrib for node in tree.iter('com.android.settingslib.RestrictedSwitchPreference')]

    before, after = read_xml(original), read_xml(staged)
    assert len(switches(before)) == 6 and switches(before) == switches(after)
    vpn, = [node for node in after.iter() if node.get(ANDROID+'key') == 'tiro_vpn_settings']
    assert vpn.get(ANDROID+'fragment') == 'com.android.settings.vpn2.VpnSettings'
    assert vpn.get(SETTINGS+'userRestriction') == 'no_config_vpn'
    assert vpn.get(SETTINGS+'isPreferenceVisible') == 'false'
    assert vpn.get(ANDROID+'persistent') == 'false'
    assert 'VpnSettings.class.getName()' in (
        staged/'src/com/android/settings/core/gateway/SettingsGateway.java').read_text()
    old = (original/DATA/'AppDataUsage.java').read_text()
    new = (staged/DATA/'AppDataUsage.java').read_text()
    start = old.index('            mRestrictAll.setChecked(!restrictAll);')
    start = old.index('\n', start)
    assert new.startswith(old[:start]) and new.endswith(old[start:])
    update = new[start:len(new) - len(old[start:])]
    assert update.count('TiroNetworkPolicy.describe(') == 1
    assert 'mPackages.size() > 1' in update
    assert 'getString(R.string.tiro_net_shared, mContext.getString(summary))' in update
    assert ('TiroNetworkPolicy.describe(hasInternetPermission, restrictAll, '
            'restrictCellular, restrictVpn, restrictWifi)') in ' '.join(update.split())
    # The explanation relies on the saved bits, never on the disabled switches.
    assert ('getAppRestrictAll(), getAppRestrictCellular(), getAppRestrictVpn(), '
            'getAppRestrictWifi(), hasInternetPermission()') in ' '.join(old.split())
    for transport in ('Cellular', 'Vpn', 'Wifi'):
        assert f'mRestrict{transport}.setChecked(!restrictAll && !restrict{transport});' in old
    assert 'setAppRestriction(POLICY_REJECT_ALL, restrict);' in old
    assert 'services.mPolicyManager.removeUidPolicy(uid, policy);' in old
    assert (staged/'res/values/tiro_network.xml').read_bytes() == (
        MODULE/'res/values/tiro_network.xml').read_bytes()
    assert 'UserHandle.myUserId()' in update
    assert 'PolicyManager' not in update and 'setAppRestrict' not in update
    assert (staged/DATA/'TiroNetworkPolicy.java').read_bytes() == (
        MODULE/DATA/'TiroNetworkPolicy.java').read_bytes()
    print('Passed Settings integration checks.')


if __name__ == '__main__':
    if len(sys.argv) not in (1, 3):
        sys.exit('Usage: python3 tests/test_network.py [original_Settings staged_Settings]')
    check_policy()
    if len(sys.argv) == 3:
        check_integration(*map(Path, sys.argv[1:]))
