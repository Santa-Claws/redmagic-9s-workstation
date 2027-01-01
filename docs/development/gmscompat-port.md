# GmsCompat on Tiro — QPR2 contract build

**Experimental, host only.** This stages upstream components outside the ROM and compiles a subset of the framework code against the existing build. No product includes, app installations, system changes, permission grants or device connections occur here.

## Reproduce

Run from this project on Linux with Python 3.12+, Bash, GNU coreutils, a JDK supporting source 17 and the completed frozen LineageOS 23.2 build. Set `LINEAGE` to the tree containing `.repo/tiro-frozen.xml` and `out`. Set `STAGE` to a new private directory outside the source tree and this repository.

```sh
scripts/play/stage.py "$LINEAGE" "$STAGE"
scripts/play/probe.sh "$LINEAGE" "$STAGE"
scripts/play/test.sh "$LINEAGE" "$STAGE"
# Diagnostic build, expected to fail on unmodified Lineage
scripts/play/probe.sh "$LINEAGE" "$STAGE" --full
```

The first command uses HTTPS. Pass `--cache "$PREVIOUS_STAGE/inputs"` to use an existing download offline. Keep the whole stage private and disposable. It includes donor APKs and Android.bp files. Avoid copying it into Soong's search path. The probe uses the local build's aidl, framework.aidl, framework.jar and libcore system modules. It assumes these artifacts came from that build. The manifest check alone cannot authenticate local artifacts.

## Provenance and observed results

The [GrapheneOS release manifest](https://github.com/GrapheneOS/platform_manifest/blob/7fbe1f9633af516174aea3d876a39b5536c075ca/default.xml) at tag 2026061602 and the Lineage framework revision `9267ac4a5fd7a2480466c486f956b5c1698b147d` share Android 16 QPR2 tag android-16.0.0_r4. During pinning, Git verified the manifest tag using [GrapheneOS allowed signers](https://grapheneos.org/allowed_signers), ED25519 fingerprint `SHA256:AhgHif0mei+9aNyKLfMZBh2yptHdw/aN7Tlh/j2eFwM`. Its default.xml matched the downloaded bytes. The initial key came via HTTPS. Subsequent runs enforce the 61 SHA-256 pins in this repository. Archive and raw file hashes are snapshot pins, without independent Git object verification for each source file. Investigate any mismatch before updating them.

- Both fresh downloads and offline staging passed. A deliberately corrupted manifest failed before publication of the stage.
- apksigner verified AppCompatConfig v6 and GmsCompatConfig v170 against the pinned signer fingerprints. Neither archive contained DEX or shared library files. The GmsCompat configuration payload matched the [companion source](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6). These historical pins support compatibility work only. Reassess config freshness and compatible Play versions before runtime testing.
- Six AIDL files processed. The contract subset emitted 27 class files including package IDs, Binder helpers, the library interface and selected generated IPC interfaces. Two IPC interfaces depend on the full GmsCompatConfig implementation and are excluded from this subset.
- The broader client probe reported 35 compile errors. Some reflect the test classpath, including missing SuppressLint. Real dependencies include ApplicationInfo.ext(), AppGlobals.getInitialPackageId(), GosPackageState flags, package installer version limits, OpenFdInterceptor and libcore hooks. The probe excludes system server, integration edits to existing framework classes and companion APK compilation. No flashable build or working Play services are implied.

## Integration gates

Compare the [16.2 port](https://github.com/halogenOS/android_manifest/wiki/Integrating-Sandboxed-Google-Play-(16.2)) with the staged upstream code. Keep upstream and downstream changes separate. Review package parsing in `inputs/server/PackageExtInit.java`, binding IDs to signatures and version floors before any hooks activate. Verify negative cases for wrong signers, untrusted callers and privileged Google packages. Review Binder, file access, process startup, class loading and install consent before enabling any product modules.

The companion's Android.bp requires GmsCompatConfig, GmsCompatLib, notification defaults and a power-save exception. Its library declares the separate gmscompat_lib certificate. Resolve signing and update trust explicitly. Keep Google Play services and Store as ordinary Owner-installed apps with no privileged permissions, root or system UID. Verify enforcing SELinux, no new Magisk grants, user confirmation for installations and updates, and removal without losing unrelated Owner apps. Test the complete build on disposable hardware before any daily-driver decision.

The [merged QPR2 experiment](../../scripts/play-merge/README.md) now compiles the adapted framework and package manager separately from this baseline. Retain the baseline failures to detect dependency changes.
