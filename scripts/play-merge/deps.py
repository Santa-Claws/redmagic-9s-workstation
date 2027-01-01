"""Resolve host compile inputs for GmsCompat from the local Soong Java graph.

Print dependency-first resource APKs and code/R jars, one absolute path per
line. The caller supplies platform APIs, generated AppSearch flags and SafeParcel
sources. No GmsCompat, Settings app, device or install artifacts are consumed.
"""

import json
import sys
from pathlib import Path
from zipfile import ZipFile

# static_libs in platform_packages_apps_GmsCompat @ 9ec311b8, except
# appsearch_flags_java_exported_lib (generated separately by the caller).
ROOTS = (
    "kotlinx_serialization_core",
    "androidx.navigation_navigation-common-ktx",
    "androidx.navigation_navigation-fragment-ktx",
    "androidx.navigation_navigation-runtime-ktx",
    "androidx.navigation_navigation-ui-ktx",
    "androidx.preference_preference",
    "SettingsLibCategory",
    "SettingsLibCollapsingToolbarBaseActivity",
    "SettingsLibFooterPreference",
)
# module_bp_java_deps combines host and device edges. Follow only Android
# edges, including the java_host_for_device wrappers used by SettingsLib.
WRAPPERS = {
    "kotlinx_coroutines": ("kotlinx_coroutines-device",),
    "kotlinx_coroutines-device": ("kotlinx_coroutines-host",),
    "guava": ("guava-android",),
    "guava-android": ("guava-android-host",),
}
HOST = {"kotlinx_coroutines-host", "kotlinx_atomicfu", "guava-android-host", "guava-both"}


def resolve(base):
    with (base.parent / "module_bp_java_deps.json").open() as f:
        graph = json.load(f)
    seen = set()
    paths = {}
    classes = set()

    def visit(name):
        if name in seen:
            return
        seen.add(name)
        module = graph[name]
        deps = module.get("static_libs", [])
        if name in WRAPPERS:
            for edge in WRAPPERS[name]:
                if edge not in deps + module.get("libs", []):
                    raise ValueError(f"missing Soong edge {name} -> {edge}")
                visit(edge)
            return
        for dep in deps:
            visit(dep)
        # Android Guava already includes this shim's only class.
        if name == "guava-listenablefuture-prebuilt-jar":
            return
        source, = module["path"]
        if not source.startswith(("external/", "prebuilts/", "frameworks/base/packages/SettingsLib/")):
            if name != "aconfig_settingstheme_exported_flags_java_lib" or source != "frameworks/base":
                raise ValueError(f"unexpected dependency {source}/{name}")
        root = base / source / name
        variant = "linux_glibc_common" if name in HOST else "android_common"
        # These two metadata-only KTX aliases were built only for APEX in
        # this tree. Their platform classes live in the non-KTX dependencies.
        if name in {"androidx.navigation_navigation-common-ktx",
                    "androidx.navigation_navigation-runtime-ktx"} and not (
                        root / variant / "package-res.apk").is_file():
            variant = "android_common_apex34"
        folder = root / variant
        artifacts = []
        apk = folder / "package-res.apk"
        if apk.is_file() or module.get("resource_dirs") or (folder / "aar").is_dir():
            artifacts += [apk, folder / "busybox/R.jar"]
        # Prefer local implementation jars. Mixed Kotlin/Java modules need
        # both jars. The Material wrapper contributes only resources.
        jars = [folder / kind / (name + ".jar")
                for kind in ("aar", "local-combined", "javac", "kotlin")]
        code = [jar for jar in jars if jar.is_file()]
        if not code and name != "com.google.android.material_material":
            raise FileNotFoundError(f"missing code jars for {name} in {folder}")
        for path in artifacts + code:
            path = path.resolve(strict=True)
            if not path.is_relative_to(base) or not path.is_file():
                raise ValueError(f"invalid Soong artifact {path}")
            if path in paths:
                continue
            with ZipFile(path) as archive:
                provided = {item for item in archive.namelist() if item.endswith(".class")}
                if provided & classes:
                    raise ValueError(f"duplicate dependency classes in {path}")
                if variant == "android_common_apex34" and provided:
                    raise ValueError(f"KTX alias unexpectedly contains code in {path}")
                classes.update(provided)
            paths[path] = None

    for name in ROOTS + ("kotlin-stdlib-jdk7", "kotlin-stdlib-jdk8", "kotlin-annotations"):
        visit(name)
    if "com/google/common/util/concurrent/ListenableFuture.class" not in classes:
        raise ValueError("Guava is missing ListenableFuture")
    return paths


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: deps.py OUT/soong/.intermediates")
    for artifact in resolve(Path(sys.argv[1]).resolve(strict=True)):
        print(artifact)
