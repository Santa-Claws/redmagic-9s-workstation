"""Rehearse dashboard integration without Android, signing keys or a USB device."""
import runpy
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

module = Path(__file__).resolve().parents[1] / 'modules/nubia-settings'
stage = runpy.run_path(str(module/'stage.py'))['stage']
a = '{http://schemas.android.com/apk/res/android}'


class NubiaSettings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/'source'
        self.parts = self.root/'parts'
        self.out = self.root/'out'
        for directory in (self.parts/'res/drawable', self.source/'res/drawable',
                          self.source/'res/xml', self.source/'src/com/android/settings/core/gateway'):
            directory.mkdir(parents=True)
        for suffix in ('', '_expressive'):
            (self.source/f'res/xml/top_level_settings{suffix}.xml').write_text(
                '<root xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '        <com.android.settings.widget.HomepagePreference\n'
                '            android:fragment="com.android.settings.system.SystemDashboardFragment"/>\n'
                '</root>')
        (self.source/'src/com/android/settings/core/gateway/SettingsGateway.java').write_text(
            '            SystemDashboardFragment.class.getName(),')
        for icon in ('fan', 'triggers', 'nubia'):
            (self.parts/f'res/drawable/ic_{icon}.xml').write_text('<vector/>')
        (self.source/'res/drawable/ic_homepage_system_dashboard.xml').write_text(
            'ic_settings_system_dashboard_expressive')
        (self.source/'res/drawable/ic_settings_system_dashboard_expressive.xml').write_text(
            'ic_settings_system_dashboard_filled')
        (self.parts/'AndroidManifest.xml').write_text(
            '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
            '<activity android:name=".fan.FanActivity" android:exported="true"/>'
            '<activity android:name=".trigger.TriggerActivity" android:exported="true"/>'
            '</manifest>')

    def test_both_layouts_and_targets(self):
        stage(self.source, self.parts, self.out)
        for suffix in ('', '_expressive'):
            xml = ET.parse(self.out/f'res/xml/top_level_settings{suffix}.xml')
            self.assertEqual([e.get(a+'key') for e in xml.getroot()], ['top_level_nubia', None])
        page = ET.parse(self.out/'res/xml/tiro_nubia.xml')
        intents = list(page.iter('intent'))
        self.assertEqual(len(intents), 2)
        for i in intents:
            self.assertEqual(i.get(a+'targetPackage'), 'org.lineageos.settings')
        self.assertFalse((self.source/'res/xml/tiro_nubia.xml').exists())
        with self.assertRaises(FileExistsError):
            stage(self.source, self.parts, self.out)

    def test_reject_missing_controls(self):
        (self.parts/'AndroidManifest.xml').write_text('<manifest/>')
        with self.assertRaises(ValueError):
            stage(self.source, self.parts, self.out)

    def test_reject_unknown_layout(self):
        (self.source/'res/xml/top_level_settings.xml').write_text('<root/>')
        with self.assertRaises(ValueError):
            stage(self.source, self.parts, self.out)


if __name__ == '__main__':
    unittest.main()
