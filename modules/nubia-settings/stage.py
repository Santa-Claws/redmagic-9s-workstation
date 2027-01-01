"""Stage a tiro-only Settings source tree outside the frozen LineageOS image."""
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

MODULE = Path(__file__).resolve().parent
ANDROID = '{http://schemas.android.com/apk/res/android}'


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('Upstream Settings changed. Review anchor ' + old)
    return source.replace(old, new)


def stage_network(dest):
    xml = dest/'res/xml/app_data_usage.xml'
    anchor = '    </com.android.settingslib.widget.UntitledPreferenceCategory>'
    shortcut = '''
        <com.android.settingslib.RestrictedPreference
            android:key="tiro_vpn_settings"
            android:fragment="com.android.settings.vpn2.VpnSettings"
            android:icon="@drawable/ic_vpn_key"
            android:title="@string/vpn_settings_title"
            android:summary="@string/tiro_net_vpn_settings"
            android:persistent="false"
            settings:isPreferenceVisible="false"
            settings:useAdminDisabledSummary="true"
            settings:userRestriction="no_config_vpn" />

'''
    xml.write_text(replace_once(xml.read_text(), anchor, shortcut + anchor))
    ET.parse(xml)
    usage = dest/'src/com/android/settings/datausage/AppDataUsage.java'
    anchor = '            mRestrictAll.setChecked(!restrictAll);'
    update = '''
            final int summary = TiroNetworkPolicy.describe(hasInternetPermission, restrictAll,
                    restrictCellular, restrictVpn, restrictWifi);
            mRestrictAll.setSummary(mPackages.size() > 1
                    ? mContext.getString(R.string.tiro_net_shared, mContext.getString(summary))
                    : mContext.getString(summary));
            final Preference vpnSettings = findPreference("tiro_vpn_settings");
            if (vpnSettings != null) {
                vpnSettings.setVisible(hasInternetPermission
                        && UserHandle.getUserId(mAppItem.key) == UserHandle.myUserId());
            }'''
    usage.write_text(replace_once(usage.read_text(), anchor, anchor + update))


def stage(source, parts, dest):
    if dest.exists():
        raise FileExistsError(dest)
    manifest = ET.parse(parts/'AndroidManifest.xml')
    for intent in ET.parse(MODULE/'res/xml/tiro_nubia.xml').iter('intent'):
        cls = intent.attrib[ANDROID+'targetClass'].removeprefix('org.lineageos.settings')
        if not any(a.get(ANDROID+'name') == cls and a.get(ANDROID+'exported') == 'true'
                   for a in manifest.iter('activity')):
            raise ValueError('Missing NubiaParts target ' + cls)
    shutil.copytree(source, dest, symlinks=True)
    for directory in ('src', 'res'):
        shutil.copytree(MODULE/directory, dest/directory, dirs_exist_ok=True)
    stage_network(dest)
    draw = dest/'res/drawable'
    for icon in ('nubia', 'fan', 'triggers'):
        shutil.copyfile(parts/f'res/drawable/ic_{icon}.xml', draw/f'ic_tiro_{icon}.xml')
    for name, target, old, new in [
        ('ic_homepage_system_dashboard', 'ic_homepage_tiro', 'ic_settings_system_dashboard_expressive', 'ic_tiro_expressive'),
        ('ic_settings_system_dashboard_expressive', 'ic_tiro_expressive', 'ic_settings_system_dashboard_filled', 'ic_tiro_nubia'),
    ]:
        (draw/f'{target}.xml').write_text(replace_once((draw/f'{name}.xml').read_text(), old, new))
    for suffix, icon in [('', 'ic_tiro_nubia'), ('_expressive', 'ic_homepage_tiro')]:
        path = dest/f'res/xml/top_level_settings{suffix}.xml'
        anchor = ('        <com.android.settings.widget.HomepagePreference\n'
                  '            android:fragment="com.android.settings.system.SystemDashboardFragment"')
        entry = f'''        <com.android.settings.widget.HomepagePreference
            android:fragment="com.android.settings.nubia.NubiaDashboardFragment"
            android:icon="@drawable/{icon}"
            android:key="top_level_nubia"
            android:order="-25"
            android:title="@string/tiro_nubia_title"
            android:summary="@string/tiro_nubia_summary" />

'''
        path.write_text(replace_once(path.read_text(), anchor, entry + anchor))
        ET.parse(path)
    gateway = dest/'src/com/android/settings/core/gateway/SettingsGateway.java'
    anchor = '            SystemDashboardFragment.class.getName(),'
    gateway.write_text(replace_once(gateway.read_text(), anchor,
        '            com.android.settings.nubia.NubiaDashboardFragment.class.getName(),\n' + anchor))


if __name__ == '__main__':
    stage(*map(Path, sys.argv[1:]))
