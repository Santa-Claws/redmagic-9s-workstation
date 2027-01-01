# Play configuration packaging gate

Run [config.sh](../../scripts/play-merge/config.sh) from the repository root with the same frozen tree, built output, reviewed stage and donor stage used by the merge check. The scope directory is unnecessary here.

```sh
bash scripts/play-merge/config.sh "$FROZEN" "$OUT" "$STAGE" "$DONOR_STAGE"
```

The check verifies both source archives against [the input hashes](../../scripts/play/inputs.sha256) before extraction. It runs the pinned Kotlin generator against the matching Lineage host protobuf compiler and Java runtime. It uses AAPT2 and the frozen API 36 resource table to model both code-free manifests, preserving the donor target SDK of 37. Temporary unsigned ZIP fixtures contain exactly the compiled manifest, resources and root payload. No Gradle signing tasks, donor prebuilt APKs, keys, network or phone are used. This models layout only. The upstream Gradle projects compile against API 37.

| Source | Holder | Version | Minimum SDK | Entry |
| --- | --- | ---: | ---: | --- |
| [GmsCompat](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6) | `app.grapheneos.gmscompat.config` | 170 | 32 | `gmscompat_config` |
| [AppCompatConfig](https://github.com/GrapheneOS/platform_packages_apps_AppCompatConfig/tree/4bcc537aea249d2caf16c5f0425437dde175f979) | `app.grapheneos.AppCompatConfig` | 6 | 34 | `app_compat_configs.pb` |

**Host result** — both payload digests, layouts and metadata passed. The decoded protobuf contained 19 distinct sorted package names including Core and Store. A deliberately invalid source archive failed before extraction. The staged framework contains the expected reader, proto filegroup reference and version limit markers. Full Soong linkage, Android parser behavior and on-device updates remain untested.

## Current temporary companion

The trim steps run after the holder layout test. The generated companion uses only its embedded configuration 170 with a length and SHA-256 check. Its strict source parser passed the [host harness](../../scripts/play-merge/parser.sh), including malformed and missing input cases. This uses a host approximation of Android types. The external updater, AppCompatConfig loader and donor store exemptions are excluded. The experimental package session code accepts only the Shell installation path for Core and Store under existing Android checks. The upstream limits below describe the reference flow. They do not constrain that lab channel. A separately verified distribution and update path remains a deployment blocker.

## Upstream version and update decisions

- Companion 1009 selects row 1008 in the [version map](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/gmscompat_config). The default Play Store session caps are **245099999** for Core and **84459999** for Store. Review5 PlayStoreHooks sets session fields and PackageInstallerSession checks them conditionally. Same-version reinstalls, installer identity and explicit policy exceptions affect enforcement. These numbers give no evidence that a current release works. Require a maintained compatible pair and a tested update path before deployment. Do not force obsolete Play builds or raise limits blindly.
- ConfigUpdateReceiver observes replacement. BinderGms2Gca requests updates through the GrapheneOS Apps provider and may wait 15 seconds. That provider is an unresolved dependency here. For ROM-managed updates, replace this call with immediate local retrieval. Keep development holder lookup off on release builds. Verify cold boot and replacement while Core is bound.
- AppCompatConf reads the base APK, caches by holder version and skips receiver registration if absent at initialization. Its checks on target package certificates and version ranges govern policy selection. Holder provenance needs its own validation. Review the generated exceptions separately, including dynamic code execution flags for Core and Store. Package generation alone authorizes no policy changes.

## Release gates

1. Prefer reviewed source builds shipped together in a signed ROM update. Reserve the holder names, use dedicated project release signers and validate installed holder identity against the expected system package and signing lineage before reading either ZIP. Preserve a monotonic version for each changed payload. Never treat a matching name or an archive checksum alone as proof of installed signer identity.
2. On a disposable build, reject wrong-signer, missing, duplicate-entry, oversized, malformed and downgraded holders. Test both readers under replacement and reboot. Retain the last verified policy on a rejected update. With no valid baseline, keep compatibility disabled and ensure Android still boots. Validate that unrelated apps gain no exceptions.
3. Test immediately below, at and above each version cap, plus same-version replacement, offline startup, absent updater and user cancellation. Verify cache invalidation and timely client refresh. Keep the existing security settings and user consent path intact.

## Upstream snapshot and update feasibility

The [production catalog](https://apps.grapheneos.org/metadata.1.0.sjson) retrieved on 2026-12-31 carried timestamp **2026-12-21 18:42:25 UTC**. The full signed response SHA-256 was `d0f09f5231386d36875411de4fce7b70cbaa33259d9ececc64e3737e94bd1b38`. I verified the detached Ed25519 signature on its exact JSON bytes using the [AppStore source default public key](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/build.gradle.kts) in memory and checked the key identifier and [minimum timestamp](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/RepoRetriever.kt#L67-L87). Trust rests on that GitHub source retrieval. This was a first observation without a locally retained high-water timestamp or independent key attestation. The URL is mutable. A newer catalog could exist.

Applying [Repo.kt's stable selection rules](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/Repo.kt#L218-L274) for primary arm64-v8a and API 36 gives these candidates. Each row combines independently selected versions. The catalog does not certify them together on this ROM.

| Assumed enabled system companion | Core | Store |
| --- | --- | --- |
| 1009, as staged | 26.32.34 (263234035) | 53.1.27 (85312740) |
| 1011, required by the highest stable variants | 26.40.32 (264032035) | 53.5.48 (85354840) |

The catalog also lists GmsCompatConfig 179 and AppCompatConfig 8. [Static dependencies](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/Repo.kt#L672-L706) require the companion to be an enabled system app. Core's dependency list includes the configuration holder and Store, with optional missing GSF and library entries. Signature verification authenticates metadata only. The separate offline APK audit below covers the 1009 candidates. Installation, functionality and update behavior remain unverified.

### Why the numbers differ

The [pinned parser](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java#L80-L303) reads the app's own long version code, visits the version map in file order and overwrites both maxima for every eligible row. Holder version 170 separately becomes the returned configuration version. For companion 1009, row 1000 applies first and row 1008 wins. The host check gives the correct result for the pinned data. Even [upstream config 179](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/1e9a6448477e0b2ec4462fe3f96138bb4d94a85c/gmscompat_config) retains this map.

Both candidate pairs exceed review5's default Play Store session ceilings. The GrapheneOS catalog uses a separate first-party delivery path. In the [newer upstream framework](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/PackageInstallerSession.java#L5192-L5239), default checks block Store-driven version changes while permitting same-version splits. Its [Store hooks](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/PlayStoreHooks.java) no longer pass those numerical limits. Copying a newer holder alone cannot reconcile these installer policies.

### Port decision

Keep the release gate closed. Review5's config_ext.xml names app.grapheneos.apps as first-party. PackageUtils returns that resource and PackageInstallerSession compares initiating package names at lines 4624 and 4933. Verify reserved package ownership, system provenance, initiating UID and signer before granting any first-party trust. Fail closed when the expected installer is absent. Retain Android's install consent and signature checks.

Project-signed configuration holders can be maintained through reviewed ROM updates with signer continuity and forward versioning. An upstream holder signed under a different identity cannot serve as an in-place update. For Google packages, require a separately reviewed, authenticated update source, persisted metadata rollback checks, complete split and signer verification, and tests of dependency resolution with project-signed holders. Preserve original Google signing identities. Verify successful update and safe rejection on a disposable build before recommending daily use.

## Reproduce the catalog check offline

Use Python 3 with `cryptography` and local unmodified copies of the [pinned AppStore Gradle source](https://raw.githubusercontent.com/GrapheneOS/AppStore/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/build.gradle.kts) and [signed catalog](https://apps.grapheneos.org/metadata.1.0.sjson). The [offline checker](../../scripts/play-merge/play-index.py) reads both files as data. It runs no Gradle code, contacts no network and saves no state.

```sh
python3 -I -B scripts/play-merge/play-index.py /path/to/build.gradle.kts /path/to/metadata.1.0.sjson --min-time 1797878545
```

The source hash pins the default verification key declaration. The checker verifies the catalog signature before parsing the JSON, enforces the observed snapshot floor and checks the complete file hash at that timestamp. Retain the largest verified timestamp separately and supply it as `--min-time` on later runs. A valid signature alone cannot establish freshness.

The comparison models stable primary ARM64 variants, SDK bounds and known static companion constraints. The newer [companion manifest](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/1e9a6448477e0b2ec4462fe3f96138bb4d94a85c/AndroidManifest.xml) declares 1011 and its [holder build](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/1e9a6448477e0b2ec4462fe3f96138bb4d94a85c/config-holder/app/build.gradle.kts) declares 179. Neither declaration proves compatibility with the staged framework. Recheck the upstream selection code when the schema changes. On the recorded snapshot the checker reproduced both rows and rejected modified source, altered catalog bytes and a minimum timestamp above the signed time.

## Offline verification of the 1009 candidates

A private download from the official Apps service using the [upstream package path](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/Repo.kt#L606) covered English, ARM64, the available Core xxhdpi resources and all feature splits. Other languages were omitted. No APK was installed or executed. Keep these files out of Git and the ROM.

| Package | Version code | APKs | Bytes | Minimum / target API |
| --- | ---: | ---: | ---: | --- |
| Core | 263234035 | 12 | 229256453 | 35 / 37 |
| Store | 85312740 | 7 | 71830857 | 34 / 37 |

[play-apks.py](../../scripts/play-merge/play-apks.py) expects the same two metadata files as the offline index checker plus `<package>/<versionCode>/*.apk` under the private directory. Use Python 3.11+ with cryptography and trusted Lineage host tools. The script accepts only the recorded catalog snapshot and local subset.

```sh
python3 -I -B scripts/play-merge/play-apks.py "$PRIVATE_CATALOG" "$OUT/host/linux-x86/bin"
```

All 19 APKs matched signed sizes and SHA-256 hashes. Wrong expected hashes were rejected for both packages. API 36 verification with apksigner passed v3 signatures and source stamp checks. Each split matched its package, version, signer and exact rotation history. AAPT2 confirmed required density and ABI split types and feature dependencies. Core contains ARM64 and ARMv7 native code. Store includes ARM64 splits for the base, data loader and WebRTC. The checker examines native library paths without loading them.

The reviewed framework's `PackageExtInit.mainGmsCerts()` recognizes certificates beginning `f0fd6c5b` and `7ce83c1b`. Store's history ends at the second certificate. Core continues to `5f239127`, which the signed catalog lists. The frozen Lineage `SigningDetails.hasSha256Certificate()` at lines 761–790 includes past signers. The verified histories therefore support the existing check without extending its pins. Confirm actual package identification in a disposable system.

Core and Store depend on each other. Core also needs the configuration holder. The newer dependency field allows skipping absent GSF and companion library. These are catalog constraints. System companion provenance, holder trust, update delivery, Android install consent and runtime compatibility still need independent verification. The Store session policy discrepancy above remains open.
