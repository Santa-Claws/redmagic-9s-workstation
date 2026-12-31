from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(all(shutil.which(tool) for tool in ("cmake", "cc", "make")), "needs host CMake and C")
class BuildCheck(unittest.TestCase):
    def test_compile(self):
        # Exercise only the temporary C project. No Pacman or display access.
        script = Path(__file__).with_name("trialcheck").read_text()
        block = script[script.index("printf "):script.index("hyprctl ")]
        with tempfile.TemporaryDirectory() as work:
            result = subprocess.run(["bash", "-euc", block], cwd=work,
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.strip(), "CMake + C OK")
