"""Test fixed USB actions without contacting Android."""
import importlib.util
from pathlib import Path
import unittest
import socket
import subprocess
import shlex
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('controller', Path(__file__).resolve().parents[1] / 'scripts/slider/control.py')
control = importlib.util.module_from_spec(spec)
spec.loader.exec_module(control)


class Input(unittest.TestCase):
    def test_key_edges(self):
        for event, state in [(b'EV_KEY KEY_RED DOWN', 1), (b'EV_KEY KEY_GREEN DOWN', 0),
                             (b'EV_SW SW_PEN_INSERTED 00000001', 1),
                             (b'EV_SW SW_PEN_INSERTED 00000000', 0),
                             (b'EV_KEY KEY_RED UP', None), (b'EV_KEY KEY_F7 DOWN', None),
                             (b'EV_KEY KEY_GREEN REPEAT', None)]:
            self.assertEqual(control.decode_event(b'[ 12.34 ] ' + event + b'  \r\n'), state)

    def test_dedicated_node(self):
        def caps(events):
            return ('add device 2: /dev/input/event12\n name: "gpio-keys_nubia"\n'
                    ' events:\n ' + events + '\n input props:\n <none>\n')
        keys = 'KEY (0001): KEY_RED KEY_GREEN'
        for event in (keys, 'SW (0005): SW_PEN_INSERTED'):
            with patch.object(control, 'adb', return_value=caps(event)):
                self.assertEqual(control.node(), '/dev/input/event12')
        for invalid in (caps(keys+' KEY_A'), caps(keys)*2, caps('KEY (0001): KEY_A')):
            with patch.object(control, 'adb', return_value=invalid), self.assertRaises(SystemExit):
                control.node()


class Actions(unittest.TestCase):
    def act(self, mode, awake=True, active=False, ended=True):
        conn = Mock()
        with patch.object(control, 'check', return_value=awake), \
             patch.object(control, 'running', return_value=active), \
             patch.object(control, 'wait_for', return_value=ended), \
             patch.object(control, 'adb'), patch.object(control.time, 'sleep'):
            control.switch(conn, mode)
        return [c.args[0].strip() for c in conn.sendall.call_args_list]

    def test_bridge(self):
        client = socket.socket()
        client.settimeout(3)
        def fake_adb(*args):
            if args[0] == 'reverse':
                self.assertEqual(args, ('reverse', '--no-rebind', 'tcp:36743', 'tcp:36743'))
                return ''
            cmd = shlex.split(args[1].split('input text ')[1])[0].replace('%s', ' ')
            self.assertTrue(cmd.endswith('&& sh rm9s-usb/bridge.sh 36743'))
            pattern = shlex.split(cmd)[6]
            for status, expected in [('slider   running source=', 0), ('slider\trunning\tsource=', 0),
                                     ('slider stopped source=', 1), ('rm9s running source=', 1)]:
                with subprocess.Popen(['grep','-q',pattern], stdin=subprocess.PIPE) as grep:
                    grep.communicate(status.encode())
                    self.assertEqual(grep.returncode, expected)
            client.connect(('127.0.0.1', 36743))
            client.sendall(b'GET /slider HTTP/1.1\r\nHost: localhost\r\n\r\n')
        with client, patch.object(control, 'adb', side_effect=fake_adb), \
             patch.object(control.subprocess, 'run', return_value=Mock(returncode=0)) as remove:
            with control.bridge(True, attach=True) as conn:
                self.assertIn(b'200 OK',client.recv(512))
                conn.sendall(b'resume\n')
                self.assertEqual(client.recv(512), b'resume\n')
            self.assertEqual(remove.call_args.args[0][-3:], ['reverse','--remove','tcp:36743'])

    def test_launch_only_when_closed(self):
        for answers in ([False], [True, True]):
            with patch.object(control, 'check', side_effect=answers), patch.object(control, 'adb') as adb:
                with self.assertRaises(SystemExit):
                    control.launch()
                adb.assert_not_called()
        with patch.object(control, 'check', side_effect=[True, False, True]), \
             patch.object(control, 'adb') as adb, patch.object(control.time, 'sleep'):
            control.launch()
            adb.assert_called_once_with('shell', 'am', 'start', '-W', '--activity-single-top', '-n', control.APP)

    def test_locked(self):
        for mode in ('workstation', 'android'):
            self.assertEqual(self.act(mode, awake=False), [])

    def test_on(self):
        self.assertEqual(self.act('workstation'), [b'start'])
        self.assertEqual(self.act('workstation', active=True), [b'resume'])

    def test_busy_desktop_never_backgrounded(self):
        with patch.object(control, 'check', return_value=True) as check, \
             patch.object(control, 'running', return_value=True), \
             patch.object(control, 'wait_for', return_value=False):
            control.switch(Mock(), 'android')
            self.assertFalse(any('keyevent HOME' in c.args[0] for c in check.call_args_list))

    def test_off(self):
        self.assertEqual(self.act('android', active=True, ended=False), [b'idle-exit'])
        self.assertEqual(self.act('android', active=True), [b'idle-exit', b'finish'])
        self.assertEqual(self.act('android'), [])


if __name__ == '__main__':
    unittest.main()
