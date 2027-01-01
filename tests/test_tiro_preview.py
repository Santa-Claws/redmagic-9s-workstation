"""Exercise the HTTP parser and handler in memory, without opening a socket."""
from contextlib import redirect_stdout, redirect_stderr
import io
import os
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, call, patch

PREVIEW = Path(__file__).resolve().parents[1] / "configs/tiro-desktop/preview"
helper = runpy.run_path(str(PREVIEW))
HOST = "Host: 127.0.0.1:12345"
PATH = "/abcdefghjkmnpq"
BODY = b"private snapshot"


class Transport:
    def __init__(self, raw, broken):
        self.raw = raw
        self.broken = broken
        self.reply = bytearray()

    def makefile(self, *args):
        return io.BytesIO(self.raw)

    def sendall(self, buf):
        if self.broken:
            raise BrokenPipeError
        self.reply.extend(buf)


class TestPreview(unittest.TestCase):
    def setUp(self):
        self.server = SimpleNamespace(server_port=12345, path=PATH, consumed=False, page=BODY)

    def request(self, path=PATH, headers=HOST, method="GET", version=" HTTP/1.1", broken=False):
        raw = f"{method} {path}{version}\r\n{headers}\r\n\r\n".encode()
        stream = Transport(raw, broken)
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            helper["Preview"](stream, ("127.0.0.1", 1), self.server)
        self.assertNotIn(PATH, out.getvalue() + err.getvalue())
        self.assertNotIn(PATH.encode(), stream.reply)
        return bytes(stream.reply)

    def test_invalid_requests_preserve_link(self):
        for path in ["/", "/wrong", "/old.html", "/" + PATH, PATH + "?x", PATH + "/", "/é"]:
            self.assertIn(b" 404 ", self.request(path))
        for headers in ["", "Host: 127.0.0.1", HOST + "\r\n" + HOST,
                        HOST + "\r\nSec-Fetch-Site: cross-site",
                        HOST + "\r\nSec-Fetch-Site: none\r\nSec-Fetch-Site: same-origin",
                        HOST + "\r\nPurpose: prefetch", HOST + "\r\nSec-Purpose: prefetch"]:
            self.assertIn(b" 404 ", self.request(headers=headers))
        for method in ["HEAD", "POST"]:
            self.assertIn(b" 501 ", self.request(method=method))
        self.assertNotIn(BODY, self.request(version=""))
        self.assertFalse(self.server.consumed)
        self.assertTrue(self.request().endswith(BODY))

    def test_single_response(self):
        for extra in ["", "\r\nSec-Fetch-Site: none", "\r\nSec-Fetch-Site: same-origin"]:
            self.server.consumed = False
            head, body = self.request(headers=HOST + extra).split(b"\r\n\r\n", 1)
            self.assertEqual(body, BODY)
            for field in [b" 200 ", b"Cache-Control: no-store", b"Referrer-Policy: no-referrer",
                          b"X-Content-Type-Options: nosniff", b"default-src 'none'"]:
                self.assertIn(field, head)
            self.assertTrue(self.server.consumed)
            self.assertIn(b" 404 ", self.request())

    def test_interrupted_write(self):
        with self.assertRaises(BrokenPipeError):
            self.request(broken=True)
        self.assertTrue(self.server.consumed)
        self.assertNotIn(BODY, self.request())

    def test_lifetime(self):
        serve = helper["serve"]
        for interrupt in [False, True]:
            factory = MagicMock()
            server = factory.return_value.__enter__.return_value
            server.server_port = 12345

            def handle_request():
                self.assertLessEqual(server.handle_request.call_count, 2)
                if server.handle_request.call_count == 2:
                    if interrupt:
                        raise KeyboardInterrupt
                    server.consumed = True

            server.handle_request.side_effect = handle_request
            with patch.dict(serve.__globals__, LocalServer=factory), patch("signal.alarm") as alarm, \
                    redirect_stdout(io.StringIO()) as out:
                serve(BODY)
            factory.assert_called_once_with(("127.0.0.1", 0), helper["Preview"])
            self.assertEqual(server.handle_request.call_count, 2)
            self.assertEqual(alarm.call_args_list, [call(120), call(0)])
            self.assertRegex(out.getvalue(), r"^http://127\.0\.0\.1:12345/[a-hjkmnp-z]{14}\n\Z")
            factory.return_value.__exit__.assert_called_once()

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "page.html"
            page.write_bytes(b"x" * 1048576)
            snapshot = helper["snapshot"](page)
            page.write_bytes(b"y" * 1048577)
            self.assertEqual(snapshot, b"x" * 1048576)
            link = Path(tmp) / "link"
            link.symlink_to(PREVIEW)
            fifo = Path(tmp) / "fifo"
            os.mkfifo(fifo)
            for p in (page, link, fifo):
                with self.assertRaises((OSError, ValueError)):
                    helper["snapshot"](p)


if __name__ == "__main__":
    unittest.main()
