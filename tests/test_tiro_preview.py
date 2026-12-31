"""Loopback test using only a temporary fixture."""
import http.client
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlparse

PREVIEW = Path(__file__).resolve().parents[1] / "configs/tiro-desktop/preview"


class TestPreview(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "page.html"
            page.write_bytes(b"sample")
            with subprocess.Popen([sys.executable, PREVIEW, page], stdout=subprocess.PIPE) as proc:
                try:
                    url = urlparse(proc.stdout.readline().decode().strip())
                    self.assertEqual(url.hostname, "127.0.0.1")
                    page.write_bytes(b"new")
                    for path, headers, status in [
                        ("/", {}, 200), ("/page.html", {}, 404),
                        ("/", {"Host": "example.invalid"}, 404),
                        ("/", {"Sec-Fetch-Site": "cross-site"}, 404)
                    ]:
                        conn = http.client.HTTPConnection(url.hostname, url.port, timeout=3)
                        try:
                            conn.request("GET", path, headers=headers)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            if status == 200:
                                self.assertEqual(response.read(), b"sample")
                                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                        finally:
                            conn.close()
                finally:
                    proc.terminate()

    def test_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "big"
            page.write_bytes(b"x" * 1048577)
            link = Path(tmp) / "link"
            link.symlink_to(PREVIEW)
            for p in (page, link):
                result = subprocess.run([sys.executable, PREVIEW, p], capture_output=True, timeout=3)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)


if __name__ == "__main__":
    unittest.main()
