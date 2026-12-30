"""Prepare a local test payload from the reviewed ARM64 package set."""
import hashlib
import io
import os
from pathlib import Path
import re
import sys
import tarfile

root = Path(sys.argv[1])
manifest = (root / "vulkan.sha256").read_bytes()
if hashlib.sha256(manifest).hexdigest() != "b3604fbe6cdcf50be8201d7ef2e988ee1f454d611e7c5eaad71a98801499b7de":
    raise ValueError("Unexpected package set")

custom = os.environ.get("TIRO_TURNIP") == "trierarch"
with tarfile.open(sys.argv[2], "w:gz", compresslevel=2) as out:
    out.add(Path(sys.argv[2]).parent / "compute", arcname="compute")
    if custom:
        pkg = (root / "vulkan-freedreno-1:27.0.0-91-aarch64.pkg.tar.xz").read_bytes()
        if hashlib.sha256(pkg).hexdigest() != "99fec79c279c40e677f54161e230a20f6cd783b9e4b579a2c71636503f2d6025":
            raise ValueError("Turnip digest")
        with tarfile.open(fileobj=io.BytesIO(pkg)) as t:
            lib = t.getmember("usr/lib/libvulkan_freedreno.so")
            out.addfile(lib, t.extractfile(lib))
        compat = (root / "compat/libdisplay-info.so.3").read_bytes()
        if hashlib.sha256(compat).hexdigest() != "219ee1c107210f814e5a1ceede4bd5fc65a76914f34b9e89ecbae7290dd0f0f1":
            raise ValueError("Display library digest")
        info = tarfile.TarInfo("usr/lib/libdisplay-info.so.3")
        info.size = len(compat)
        out.addfile(info, io.BytesIO(compat))
    if os.environ.get("TIRO_EGL") == "1":
        if not custom:
            raise ValueError("EGL requires reviewed matching Mesa build")
        out.add(Path(sys.argv[2]).parent / "egl-test", arcname="egl-test")
        egl = (root / "egl.sha256").read_bytes()
        if hashlib.sha256(egl).hexdigest() != "4ab54cde814dee20b358dc90da7de395c2930284385174ae653947d22a41eac6":
            raise ValueError("Unexpected EGL package set")
        manifest += egl
        pkg = (root / "mesa-1:27.0.0-91-aarch64.pkg.tar.xz").read_bytes()
        if hashlib.sha256(pkg).hexdigest() != "371c9836aa78fa78793346c9fae6d0ffffde4d5a3022ba99c4e7880d82ccb528":
            raise ValueError("Mesa digest")
        with tarfile.open(fileobj=io.BytesIO(pkg)) as t:
            for m in t:
                if not (m.name.startswith(("usr/lib/libEGL_mesa.", "usr/lib/libgbm.", "usr/lib/libgallium-"))
                        or m.name in ("usr/lib/dri/kgsl_dri.so", "usr/lib/dri/libdril_dri.so",
                                      "usr/share/glvnd/egl_vendor.d/50_mesa.json")):
                    continue
                if m.issym() and "/" not in m.linkname:
                    out.addfile(m)
                elif m.isfile():
                    out.addfile(m, t.extractfile(m))
                else:
                    raise ValueError(m.name)
    for line in manifest.decode().splitlines():
        sha, name = line.split()
        pkg = (root / "distro" / name).read_bytes()
        if hashlib.sha256(pkg).hexdigest() != sha:
            raise ValueError(name)
        if name.endswith(".sig"):
            continue
        with tarfile.open(fileobj=io.BytesIO(pkg)) as t:
            for m in t:
                # Both drivers declare API 1.4.363. Use the relocatable ICD manifest.
                if custom and (m.name == "usr/lib/libvulkan_freedreno.so" or name.startswith("vulkan-mesa-")):
                    continue
                if m.name not in ("usr/bin/vulkaninfo", "usr/share/vulkan/icd.d/freedreno_icd.json") and not re.fullmatch(r"usr/lib/[^/]+[.]so(?:[.][^/]+)?", m.name):
                    continue
                if m.issym() and "/" not in m.linkname:
                    out.addfile(m)
                elif m.isfile():
                    out.addfile(m, t.extractfile(m))
                else:
                    raise ValueError(m.name)
