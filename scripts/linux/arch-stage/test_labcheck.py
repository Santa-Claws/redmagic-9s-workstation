"""Exercise the guest waveform generator without opening an audio device."""
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

from send_trial import command


class LabCheck(unittest.TestCase):
    def test_transfer_names(self):
        for opts, name in (({}, "tirolab.tar.xz"), ({"profile": True}, "trial-profile.sh"),
                           ({"lab": True}, "labcheck"), ({"ctl": True}, "trialctl")):
            self.assertIn(f"f={name};", command(1234, "/test", "0"*64, **opts))

    def test_waveform(self):
        script = Path(__file__).with_name("labcheck").read_text()
        program = script.split("<<'PY'\n")[1].split("\nPY\n")[0]
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "test.wav"
            for mode in ("silent", "notes"):
                subprocess.run([sys.executable, "-", dest, mode], input=program,
                               text=True, check=True)
                with wave.open(str(dest)) as audio:
                    self.assertEqual(audio.getparams()[:4], (1, 2, 48000, 72000))
                    samples = struct.unpack("<72000h", audio.readframes(72000))
                self.assertEqual(max(map(abs, samples)), 1900 if mode == "notes" else 0)
                self.assertFalse(any(samples[24000:36000]))
                self.assertFalse(any(samples[60000:]))
                if mode == "notes":
                    for offset, expected in ((0, 262), (36000, 392)):
                        count = sum(samples[i] <= 0 < samples[i+1]
                                    for i in range(offset, offset+23999))
                        self.assertAlmostEqual(count, expected, delta=1)
