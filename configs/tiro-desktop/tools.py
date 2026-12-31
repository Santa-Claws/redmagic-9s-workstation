"""Build an offline, relocatable tool bundle from verified Arch ARM packages."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import posixpath
import sys
import tarfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts/linux/arch-stage"))
import stage as packages


def collect(archive, source, links, names, group):
    with tarfile.open(source, "r:xz") as package:
        for entry in package:
            path = entry.name
            if entry.isdir() or not path.startswith(("usr/bin/", "usr/lib/", "usr/share/")):
                continue
            if path.startswith(("usr/share/doc/", "usr/share/man/", "usr/lib/luarocks/")):
                continue
            if group == "build" and not (path in {"usr/bin/cmake", "usr/bin/node", "usr/bin/ctest"}
                                         or path.startswith(("usr/share/cmake/", "usr/share/licenses/"))
                                         or (path.startswith("usr/lib/") and ".so" in path)):
                continue
            if ".." in path.split("/") or posixpath.normpath(path) != path or path in names:
                raise ValueError(path)
            names.add(path)
            member = tarfile.TarInfo(path)
            member.mode = 0o755 if entry.mode & 0o111 else 0o644
            if entry.islnk() and entry.linkname == "usr/bin/fish" and path in ("usr/bin/fish_indent", "usr/bin/fish_key_reader"):
                member.type = tarfile.SYMTYPE
                member.linkname = "fish"
                links.append((member, entry.linkname))
                continue
            if entry.issym():
                dest = entry.linkname
                if not dest.startswith("/"):
                    dest = posixpath.join(posixpath.dirname(path), dest)
                dest = posixpath.normpath(dest).lstrip("/")
                if not dest.startswith(("usr/lib/", "usr/bin/")):
                    raise ValueError(dest)
                member.type = tarfile.SYMTYPE
                member.linkname = posixpath.relpath(dest, posixpath.dirname(path))
                links.append((member, dest))
            elif entry.isfile():
                member.size = entry.size
                archive.addfile(member, package.extractfile(entry))
            else:
                raise ValueError(path)


GROUPS = {"npm": ("npmcheck",), "tools": ("nvim", "toolscheck"), "build": ("cmake", "node", "ctest", "buildcheck")}


def bundle(audit, fetch=False, group="tools"):
    helpers = GROUPS[group]
    ring = audit.resolve() / "keyring.gpg"
    if packages.digest(ring) != packages.RING:
        raise ValueError("Keyring mismatch")
    cache = audit / "stage/tiro-tools"
    cache.mkdir(parents=True, exist_ok=True)
    result = io.BytesIO()
    links, names = [], set()
    with tarfile.open(fileobj=result, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for row in (HERE / (group + ".lock")).read_text().splitlines():
            spec = packages.parse(row)
            packages.verify(spec, cache, ring, not fetch)
            collect(archive, cache / spec[0], links, names, group)
        for link, target in links:
            if any(n.startswith(link.name + "/") for n in names):
                raise ValueError(link.name)
            if target not in names and not any(n.startswith(target + "/") for n in names):
                raise ValueError(target)
            archive.addfile(link)
        for name in helpers:
            data = (HERE / ("run-build" if name in ("cmake", "node", "ctest") else name)).read_bytes()
            member = tarfile.TarInfo(name)
            member.mode, member.size = 0o755, len(data)
            archive.addfile(member, io.BytesIO(data))
    return result.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--group", choices=GROUPS, default="tools")
    args = parser.parse_args()
    os.umask(0o077)
    data = bundle(args.audit, args.fetch, args.group)
    print("Verified bundle bytes", len(data), hashlib.sha256(data).hexdigest())
