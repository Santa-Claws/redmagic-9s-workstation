# Sandboxed Play and scopes integration lab

Host-only experiment for the frozen tiro LineageOS 23.2 tree. Follow the [upstream contract probe](../../docs/development/gmscompat-port.md) first. The [GrapheneOS model](https://grapheneos.org/usage#sandboxed-google-play) keeps Google apps unprivileged. The [halogenOS 16.2 guide](https://github.com/halogenOS/android_manifest/wiki/Integrating-Sandboxed-Google-Play-(16.2)) supplied a smaller Android 16 QPR2 patch set. Neither project supports this local build.

## Run from the workstation repository

Use trusted, private directories outside the ROM checkout. Set SOURCE to the frozen source root, LINEAGE to the build root containing out and .repo/tiro-frozen.xml, and LAB to an empty directory. Use Bash, Git with partial clones, curl, GNU coreutils, Python 3.12+ and a JDK supporting Java 17. Keep the original completed Soong intermediates available. The compiler builds and runs a small host test from the pinned source. Never run it as root.

```sh
set -eu
p="$PWD/scripts/play-merge"
rc=0
python3 -B "$p/stage.py" "$SOURCE" "$LINEAGE/.repo/tiro-frozen.xml" \
    "$LAB/cache" "$LAB/port" --fetch || rc=$?
test "$rc" -eq 1
cut -f1 "$LAB/port/report.tsv" | sort | uniq -c
python3 -B "$p/test.py" "$LAB/port"
"$p/scopes.sh" "$LAB/inputs"
"$p/compile.sh" "$SOURCE" "$LINEAGE/out" "$LAB/port" "$LAB/inputs"
```

Staging intentionally exits 1 for unresolved review items. An exception can also return 1. Require all checks, inspect the report and confirm the counts. Partial Git clones may fetch more objects even without --fetch. Keep the cache private. No donor keys are placed in the review tree.

## Observed results

* The 22 projects in revisions.tsv yielded 403 changed paths. 294 were clean, 48 merged, three had development overrides removed, and two needed adjacent additions reconciled. The compiler checks the entire 347-file review tree by SHA-256.
* 51 changes remain held across ART, SELinux, Shell and metalava. Two key files and two mode changes were excluded. DownloadProvider keeps Lineage validation, leaving Play self-update behavior open. ExternalStorageProvider retains media revocation and runtime permission checks. AppsFilterImpl retains the existing microG check. Review package visibility before enabling any of this.
* The stand-alone compile generated 28 runtime, 1,034 framework and 368 system server and protobuf classes, including PackageManagerService and PackageExtInit. MediaProvider's LocalCallingIdentity and StorageScopesHooks also compiled. Resource and Java warnings remain. These checks use existing implementation jars and do not enforce every Soong API boundary.
* The harness exercises the staged package identity and activation methods with simulated Android signing results. It checks both build types, wrong signers, an unrelated package, a parse error, Play services version limits and privileged app exclusion. The donor uses a zero Store version floor. Do not treat this as a safe install version. Real APK parsing, certificate rotation and upgrade consent require independent tests.

## Before integration

1. Review the native and held changes separately. Keep enforcing SELinux, existing platform trust and the Shell boundary intact. Build the companion, config and library with explicit signer and update policy. Verify Binder caller identity, install consent and negative cases on a disposable target. No product inclusion or OTA is generated here.
2. The two storage framework files match the GrapheneOS 2026061602 inputs. Five additional contact and redirection classes compile. The redirected provider and ScopedContactsProvider remain isolated as reference sources. The donor overrides authority validation that is private on Lineage. Preserve URI, caller and cross-user checks before connecting any provider. Test synthetic contacts, media, direct URIs, stale grants and revocation including already open sessions.
3. Audit the permission UI and exercise the full app lifecycle before daily use. Follow the [Owner plan](../../docs/development/sandboxed-play.md) and [Instagram review](../privacy/README.md). No Play components or scope hooks have been deployed.
