# Sandboxed Play and scopes integration lab

Host integration tests for the frozen tiro LineageOS 23.2 tree. Follow the [upstream contract probe](../../docs/development/gmscompat-port.md) first. The [GrapheneOS model](https://grapheneos.org/usage#sandboxed-google-play) keeps Google apps unprivileged. The [halogenOS 16.2 guide](https://github.com/halogenOS/android_manifest/wiki/Integrating-Sandboxed-Google-Play-(16.2)) supplied a smaller Android 16 QPR2 patch set. Neither project supports this local build.

For the Android 16 and SDK 1011 integration results, see [framework and server replay](../../docs/development/play-services-bundle.md) and [API visibility](../../docs/development/play-services-bundle-api.md). Both run with Play disabled.

The [VirtIO inventory](../../docs/development/play-virtio.md) checks which source projects and how much disk space a separate Android 16 test system would need.

Start with the [Owner readiness table](../../docs/development/play-owner-blockers.md). Follow [the disabled platform layer](../../docs/development/play-services-platform.md), [Soong discovery](../../docs/development/play-services-rediscovery.md), [first resume](../../docs/development/play-services-first-resume.md), [disposable client results](../../docs/development/play-services-foreground-trial.md) and [host state retirement](../../docs/development/play-services-initial-state.md) for the current startup experiments. Building these fixtures leaves Google Play disabled.

## Run from the workstation repository

Use trusted, private directories outside the ROM checkout. Set SOURCE to the frozen source root, LINEAGE to the build root containing out and .repo/tiro-frozen.xml, LAB to an empty directory and DONOR to the completed upstream contract stage. Use Bash, Git with partial clones, curl, GNU coreutils, Python 3.12+ and a JDK supporting Java 17 and the [parser fixture](parser.sh) (tested with JDK 25). Keep the original completed Soong intermediates available. The compiler builds and runs a small host test from the pinned source. Never run it as root.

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
"$p/compile.sh" "$SOURCE" "$LINEAGE/out" "$LAB/port" "$LAB/inputs" "$DONOR"
```

Staging intentionally exits 1 for unresolved review items. An exception can also return 1. Require all checks, inspect the report and confirm the counts. Partial Git clones may fetch more objects even without --fetch. Keep the cache private. No donor keys are placed in the review tree.

## Observed results

* The 22 projects in revisions.tsv yielded 403 changed paths. 293 were clean, 48 merged, three had development overrides removed, one tightened library loading, and two needed adjacent additions reconciled. The compiler checks the entire 347-file review tree by SHA-256.
* 51 changes remain held across ART, SELinux, Shell and metalava. Two key files and two mode changes were excluded. DownloadProvider keeps Lineage validation, leaving Play self-update behavior open. ExternalStorageProvider retains media revocation and runtime permission checks. AppsFilterImpl retains the existing microG check. Review package visibility before enabling any of this.
* The compiler copies the review directory into private temporary storage, applies the [pinned preview transforms](../../docs/development/play-preview.md) and checks the resulting hash. [Held changes](../../docs/development/play-held.md) describe unresolved platform dependencies. The installed ROM, original checkout and original output are unchanged.
* Host checks passed for 27 runtime and 1,029 framework classes, 356 server classes and 254 additional classes including providers. [SystemServer and Owner Settings](../../docs/development/play-wiring.md), 142 permission service classes and 20 changed PermissionController classes compiled. Counts describe individual compiler passes with existing implementation jars. The checks leave full Soong API, boot classpath, APEX and SELinux validation open.
* The [package test](identity.py) uses simulated Android signing results in both build types. It covers a mismatched signer, an unrelated package, a parse error, a Core version limit and privileged package exclusion. The donor Store floor is zero. Independent [APK and signing history checks](../../docs/development/play-config.md) do not establish installer consent, runtime compatibility or a safe update policy.

## Owner build constraints

The temporary build restores the Lineage platform permission manifest and removes unrelated USB, Android Auto, phone, default grant, native loader and package permission changes. The preview disables role activation. Its intermediate policy models only signed, unprivileged Play services and Store, keeps installation of those two packages restricted to Shell in this experiment, and omits the optional AppCompatConfig loader. Package install confirmations for other apps remain required. See [prompt checks](../../docs/development/play-prompts.md). These restrictions can prevent expected Play features from working.

The compiler rebuilds the Java Binder generator and checks real generated proxy visibility and SafeParcel relocation. It compiles 59 library and dependency classes. A disabled library, a user-installed copy or an updated system copy fails the staged load check. A separate release signer pin and boot failure tests are still needed. The temporary companion compiles with AIDL, resources, Kotlin, Java and DEX (201 classes). Its parser checks embedded configuration 170 and rejects corrupt or missing assets. The separate holder layout test remains a reference for upstream packaging.

## Test boundaries

* [Binder guards](../../docs/development/play-binder.md) cover 22 restricted and five ordinary entry points at source level. The host checks include 66 synthetic caller, process, activity and settings cases plus separate session and [emulated settings](../../docs/development/play-settings.md) tests. The [three-APK fixture](fixture/README.md) ran on API 36 using real caller UIDs and simulated eligibility. The actual companion was never installed.
* [Contacts](../../docs/development/play-contacts.md) compiled in isolation with 24 synthetic selections, 20 ownership lookups and [40 filter tests](../../docs/development/play-contact-test.md). MediaProvider's LocalCallingIdentity and StorageScopesHooks compiled. See [stale access tests](../../docs/development/play-storage.md) and the [revocation prototype](../../docs/development/play-revoke.md). Scope enforcement, revocation, URI and permission UI behavior still need an integrated system.
* These tests produce no flashable image or OTA. Validate an isolated product with an enforcing policy, boot, recovery, update and rollback checks before considering the [Owner plan](../../docs/development/sandboxed-play.md). Avoid using daily accounts in test builds. The [Instagram review](../privacy/README.md) remains independent of Play.

## Additional host checks

The shared [permission guard](../../docs/development/play-permission-guard.md) preserves the stock permission service and narrows the scope experiment. The [API comparison](../../docs/development/play-api.md) exercises both source and declaration deltas. [Messaging sender policy](../../docs/development/play-send-policy.md) and [installer version policy](../../docs/development/play-update-policy.md) remain isolated tests. No command enables Play or changes an installed package.

The [isolated build graph](../../docs/development/play-graph.md) checks that
Soong and Make accept the disabled preview. The
[installer request test](../../docs/development/play-installer-request.md)
replays four Android checks and explains why the reviewed Store remains blocked.

The [API graph extractor](../../docs/development/play-api-graph.md) and
[Metalava replay](../../docs/development/play-api-replay.md) compare the
internal framework candidate to the stock build. The
[installer lifecycle](../../docs/development/play-installer-lifecycle.md)
and [configuration 179 tests](../../docs/development/play-config-path.md)
track separate blockers to running the Store.

See the [restricted build and exact checks](../../docs/development/play-restricted.md) for the 339-file profile. The last pass in compile.sh checks the [312-file standalone framework](../../docs/development/play-standalone.md) without the client loader or modified AIDL generator.
