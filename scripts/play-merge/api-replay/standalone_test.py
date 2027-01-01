"""Exercise the companion-only trust gate on a JVM with synthetic package records."""
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
TRUST = "frameworks/base/core/java/com/android/internal/gmscompat/GmsCompatTrust.java"
PIN = "a9898bb7825afa08cc194bbf8cdd38579cd95f0afc8f4957e3a1c9fe77854e7f"


def test(tree):
    path = tree / TRUST
    if path.resolve(strict=True) != path or sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("Unexpected companion gate")
    java = path.read_text()
    policy = java[java.index("    // Build-time policy"):java.rindex("}")]
    template = (HERE / "StandaloneFixture.java.in").read_text()
    with TemporaryDirectory() as scratch:
        dest = Path(scratch) / "StandaloneFixture.java"
        for profile in ("disabled", "fixture"):
            body = policy
            if profile == "fixture":
                # Only replace the pin inside the test double. A single byte is not a certificate.
                fake = sha256(bytes([2])).hexdigest()
                body = policy.replace("APP_PIN = null;", f'APP_PIN = "{fake}";')
            dest.write_text(template.replace("@TRUST@", body))
            run(["javac", "--release", "17", "-proc:none", dest], check=True, timeout=30)
            run(["java", "-cp", scratch, "StandaloneFixture", profile], check=True, timeout=20)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: standalone_test.py STANDALONE/tree")
    test(Path(sys.argv[1]).absolute())
