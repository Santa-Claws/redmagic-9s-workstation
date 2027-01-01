"""Generate a disabled, in-memory companion source overlay for isolated host review."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from shutil import copyfile
from subprocess import PIPE, run
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import sys
import tarfile

HERE = Path(__file__).resolve().parent
APP = "packages/apps/GmsCompat/"
SEARCH = "packages/modules/AppSearch/"
ROOT = "platform_packages_apps_GmsCompat-9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/"
ARCHIVE = "91d8a42470f598fff83ae45e458be1529d51bfaa22d39b34ea81820dda8cb3e2"
CONFIG = "e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244"
RESULT = "bd1ac0a1509a57301e4741c28dd25c3a7929f22656d94cd124465f3fe303b063"
PINS = {
    "framework": ("cc48bf786e15e72415293d89275ed622f8d77853695b1f5e6e7e863d9c66eb9d",
                  "8d25a72bc8e672528e584e38d0924610b615c69fc15b2167a52209927ce9e868"),
    "flags": ("d369d02ed9776cc31d803922b46144eb0d644ebeade4544ed88b2877a88e574d",
              "36bf5cab580a812a328d3a7edff7583cf518f9b909b460469ea9ed0688e57e68"),
    "safeparcel-processor": ("531f0421b08a78b3c809e74d69484f22130834a189d135c5cbaf0fc8b094f16b",
                             "b7ee6145d44fe5e90abb35b0a51e803b6bc5dd6a3fd035b9c7fdc79bd3a23494"),
}
LICENSE = '''package {
    default_applicable_licenses: ["tiro_gmscompat_license"],
}

license {
    name: "tiro_gmscompat_license",
    visibility: ["//packages/apps/GmsCompat:__subpackages__"],
    license_kinds: ["SPDX-license-identifier-MIT"],
    license_text: ["LICENSE"],
}

'''
GATE = '''    // Source review only. No certificate provider or product inclusion.
    enabled: false,
    visibility: ["//packages/apps/GmsCompat:__subpackages__"],
    min_sdk_version: "36",
    target_sdk_version: "36",
    certificate: ":tiro_review_%s_cert",
'''
VISIBILITY = '"//packages/apps/GmsCompat", "//packages/apps/GmsCompat/lib"'


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(files):
    return sha256(b"".join(sha256(data).hexdigest().encode() + b"  " + name.encode() + b"\n"
                           for name, data in sorted(files.items()))).hexdigest()


RESTRICTED_RESULT = "e0ee9025779a334f4a5c78a882f3e8cb8b2d91931e2206441c55e4cefc237571"


STANDALONE_RESULT = "0f0e592e447d78919ada9f7ba49e2534700c08529ecb3285d1954a1f9609860f"


def validate(files, *, restricted=False, standalone=False):
    """Verify the exact module set for one explicit stage, including its runtime source."""
    name = "{http://schemas.android.com/apk/res/android}name"
    expected_modules = [("", "companion"), ("lib/", "library")]
    if standalone:
        check(restricted and not any(n.startswith(APP + "lib/") for n in files), "Unexpected client module")
        expected_modules.pop()
    for prefix, role in expected_modules:
        bp = files[APP + prefix + "Android.bp"].decode()
        check(bp.count("android_app {") == 1 and "\n    enabled: false,\n" in bp
              and bp.count("certificate:") == 1 and f'":tiro_review_{role}_cert"' in bp
              and "privileged:" not in bp and "prebuilt_etc" not in bp, "unsafe app declaration")
        manifest = ET.fromstring(files[APP + prefix + "AndroidManifest.xml"])
        expected = [] if prefix else [
            "android.permission.FOREGROUND_SERVICE",
            "android.permission.FOREGROUND_SERVICE_SPECIAL_USE",
            "android.permission.POST_NOTIFICATIONS",
            "android.permission.QUERY_ALL_PACKAGES",
            "app.grapheneos.gmscompat.SIGNATURE_PROTECTED_PERMISSION",
        ]
        check([e.get(name) for e in manifest.findall("uses-permission")] == expected, "permission drift")
    check(sha256(files[APP + "assets/gmscompat_config"]).hexdigest() == CONFIG, "asset drift")
    actual = digest(files)
    expected = STANDALONE_RESULT if standalone else RESTRICTED_RESULT if restricted else RESULT
    check(actual == expected, "Unexpected module overlay digest " + actual)
    return actual


def _unpack(donor, app):
    data = (donor / "inputs/platform_packages_apps_GmsCompat.tar.gz").read_bytes()
    check(sha256(data).hexdigest() == ARCHIVE, "Unexpected donor archive")
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
        for item in archive:
            if item.isdir() and item.name == ROOT.rstrip("/"):
                continue
            check(item.name.startswith(ROOT) and (item.isdir() or item.isfile()), "Unexpected archive member")
            if item.isdir():
                continue
            name = item.name[len(ROOT):]
            check(not Path(name).is_absolute() and ".." not in Path(name).parts, "Invalid path")
            leaf = name.removeprefix("lib/")
            if (leaf in ("Android.bp", "AndroidManifest.xml", "jarjar-rules.txt")
                    or leaf.startswith(("src/", "res/")) or name in ("LICENSE", "gmscompat_config")):
                dest = app / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as stream:
                    stream.write(archive.extractfile(item).read())


def _dependencies(frozen):
    refs = {
        "external/kotlinc": "kotlin-serialize-compiler-plugin",
        "external/kotlinx.serialization": "kotlinx_serialization_core",
        "build/soong/licenses": "SPDX-license-identifier-MIT",
    }
    for lib in ("Category", "CollapsingToolbarBaseActivity", "FooterPreference"):
        refs["frameworks/base/packages/SettingsLib/" + lib] = "SettingsLib" + lib
    for lib in ("navigation-common-ktx", "navigation-fragment-ktx", "navigation-runtime-ktx",
                "navigation-ui-ktx", "preference"):
        family = lib.split("-")[0]
        refs[f"prebuilts/sdk/current/androidx/m2repository/androidx/{family}/{lib}/*"] = f"androidx.{family}_{lib}"
    for pattern, module in refs.items():
        path, = frozen.glob(pattern + "/Android.bp")
        check(f'name: "{module}"' in path.read_text(), "Missing dependency " + module)


def generate(frozen, review, donor, scratch):
    """Return relative path -> bytes. Only writes inside an ephemeral scratch child."""
    frozen, review, donor, scratch = (Path(p).resolve(strict=True) for p in (frozen, review, donor, scratch))
    check(not (frozen / APP).exists() and not (review / APP).exists(), "App collision")
    check(not scratch.stat().st_mode & 0o077 and all(not scratch.is_relative_to(p)
          for p in (frozen, review, donor)), "Use a private scratch directory outside inputs")
    fmt = frozen / "prebuilts/build-tools/linux-x86/bin/bpfmt"
    check(sha256(fmt.read_bytes()).hexdigest() ==
          "d04efedee2665d0e07739f46fc1d6e656a1f429f2ac1aac3069554b29963eb45", "Unexpected bpfmt")
    _dependencies(frozen)
    files = {}
    for folder, pins in PINS.items():
        name = SEARCH + folder + "/Android.bp"
        data = (review / name).read_bytes()
        check((sha256((frozen / name).read_bytes()).hexdigest(), sha256(data).hexdigest()) == pins,
              "Unexpected AppSearch " + folder)
        if folder == "framework":
            data = data.replace(b'name: "framework-appsearch-safeparcel-sources",',
                                f'name: "framework-appsearch-safeparcel-sources",\n    visibility: [{VISIBILITY}],'.encode())
        else:
            data = data.replace(b'"//packages/apps/GmsCompat:__subpackages__"', VISIBILITY.encode())
        files[name] = data

    with TemporaryDirectory(dir=scratch, prefix="modules.") as tmp:
        app = Path(tmp) / "companion.review"
        rpc = Path(tmp) / "rpc"
        _unpack(donor, app)
        run([sys.executable, "-I", HERE / "rpc.py", donor, rpc], cwd=tmp, check=True)
        for item in ("RpcProvider.kt", "Role.kt", "transactions/BinderGms2Gca.kt",
                     "transactions/BinderClientOfGmsCore2Gca.kt"):
            copyfile(rpc / item, app / "src/app/grapheneos/gmscompat" / Path(item).name)
        for script in ("companion.py", "pending.py", "settings.py"):
            run([sys.executable, "-I", HERE / script], cwd=app, check=True)
        for p in app.rglob("*"):
            if p.is_dir() or p == app / "gmscompat_config":
                continue
            files[APP + p.relative_to(app).as_posix()] = p.read_bytes()

    main = APP + "Android.bp"
    lib = APP + "lib/Android.bp"
    bp = files[main].decode().split("    required: [")[0]
    bp += '    required: ["GmsCompatLib"],\n}\n'
    files[main] = (LICENSE + bp.replace("    platform_apis:", GATE % "companion" + "    platform_apis:")).encode()
    bp = files[lib].decode().replace('    certificate: "gmscompat_lib",\n',
                                    GATE % "library" + '    aidl: {\n        local_include_dirs: ["src"],\n    },\n')
    files[lib] = (LICENSE.split("license {")[0] + bp).encode()
    for path, data in files.items():
        if path.endswith("/Android.bp"):
            files[path] = run([fmt, "-o"], input=data, stdout=PIPE, check=True, cwd=scratch).stdout
    validate(files)
    return files


if __name__ == "__main__":
    if len(sys.argv) != 5:
        sys.exit("Usage: modules.py FROZEN STAGE/review DONOR_STAGE PRIVATE_SCRATCH")
    result = generate(*sys.argv[1:])
    print(len(result), "files, disabled app modules", validate(result))
