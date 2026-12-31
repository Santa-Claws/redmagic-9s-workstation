import unittest

from audit_actions import LOCAL, candidates, report


class Actions(unittest.TestCase):
    def test_multitrigger(self):
        hook = """[Trigger]
Type = Path
Operation = Upgrade
Target = usr/share/icons/*/
Target = !usr/share/icons/*/?*
[Trigger]
Type = Package
Operation = Remove
Target = demo
[Action]
Exec = /never/run
"""
        self.assertEqual(candidates(hook, ["demo"], ["usr/share/icons/a/b/"]), 1)
        self.assertEqual(candidates(hook, ["demo"], []), 0)

    def test_empty_metapackage(self):
        base = LOCAL + "demo-1-2/"
        data = {base + "desc": "%NAME%\ndemo\n\n%VERSION%\n1-2\n",
                base + "files": "", base + "install": "exit 1",
                "a.hook": "[Trigger]\nType=Package\nOperation=Install\nTarget=demo"}
        self.assertEqual(report(data, {"demo": "1-2"}), (["demo"], {"a.hook": 1}))
        data[base + "desc"] = data[base + "desc"].replace("demo", "other")
        with self.assertRaises(ValueError):
            report(data, {"demo": "1-2"})

    def test_unknown_type(self):
        with self.assertRaises(KeyError):
            candidates("[Trigger]\nType=Other\nTarget=*\nOperation=Upgrade", [], [])
