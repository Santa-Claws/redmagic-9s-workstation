"""Fetch only on explicit invocation. The test process reads a private, pinned local cache."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import os
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
INDEX = "1a52e59a361436fc63dd8600f03fd4f930572e26d36a4aa8ab27d6a722d76c39"
CENTRAL = "https://repo.maven.apache.org/maven2/"
GOOGLE = "https://dl.google.com/dl/android/maven2/"
LIMIT = 40_000_000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def private(path):
    path = path.resolve(strict=True)
    st = path.stat()
    require(path.is_dir() and st.st_uid == os.getuid() and not st.st_mode & 0o077
            and not path.is_relative_to(HERE.parents[1]), "use private storage outside this checkout")
    return path


@dataclass(frozen=True)
class Archive:
    digest: str
    name: str
    url: str

    def read(self, src):
        require(src.is_file() and not src.is_symlink() and 0 < src.stat().st_size <= LIMIT,
                "missing or invalid archive " + self.name)
        content = src.read_bytes()
        require(sha256(content).hexdigest() == self.digest, "digest mismatch " + self.name)
        return content


def pinned():
    lock = (HERE / "requirements.sha256").read_bytes()
    require(sha256(lock).hexdigest() == INDEX, "dependency list drift")
    seen = set()
    for row in lock.decode("ascii").splitlines():
        digest, spec = row.split("  ")
        group, name, version, ext = spec.split(":")
        require(all(re.fullmatch(r"[A-Za-z0-9][-A-Za-z0-9._]*", item)
                    for item in (group, name, version)) and ext in ("aar", "jar"), "bad coordinate")
        stem = name + "-" + version
        require(stem not in seen, "classpath collision")
        seen.add(stem)
        filename = stem + "." + ext
        origin = GOOGLE if group.startswith("androidx.test") else CENTRAL
        url = origin + "/".join([group.replace(".", "/"), name, version, filename])
        yield Archive(digest, filename, url)


def jars(cache, dest):
    dest.mkdir(mode=0o700)
    for a in pinned():
        data = a.read(cache / a.name)
        if a.name.endswith(".aar"):
            with ZipFile(BytesIO(data)) as z:
                require(z.namelist().count("classes.jar") == 1 and
                        z.getinfo("classes.jar").file_size <= LIMIT, "unexpected classes")
                data = z.read("classes.jar")
        (dest / Path(a.name).with_suffix(".jar")).write_bytes(data)


def fetch(cache):
    # Do not replace existing archives, trust local curl configuration or execute build scripts.
    with TemporaryDirectory(dir=cache) as work:
        for a in pinned():
            dest = cache / a.name
            if not dest.exists() and not dest.is_symlink():
                new = Path(work) / a.name
                subprocess.run(["/usr/bin/curl", "-q", "--fail", "--silent", "--show-error",
                                "--proto", "=https", "--connect-timeout", "8", "--max-time", "90",
                                "--retry", "2", "--max-filesize", str(LIMIT), "-o", new, a.url],
                               check=True, timeout=300)
                a.read(new)
                os.link(new, dest)
                new.unlink()
            a.read(dest)
    print("Verified", len(list(pinned())), "host artifacts.")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3 or sys.argv[1] != "fetch":
        sys.exit("artifacts.py fetch PRIVATE_CACHE")
    fetch(private(Path(sys.argv[2])))
