# Closed Play catalog review for Owner

**Blocked.** One historical signed index reproduces the selected three-package inventory. Both Google version codes exceed the current [project limits](play-update-policy.md). The disabled framework accepts no ordinary installer for these two packages. This host test has no installation approval result.

## Reproduce

From the project root, use Python 3.11+ with cryptography. The two metadata runs require the private, previously collected [catalog files](play-config.md), `metadata.1.0.sjson` and `build.gradle.kts`. The third run also needs the disabled overlay7 tree. None opens APKs.

```sh
python3 -IB scripts/play-merge/catalog-trial/test.py
python3 -IB scripts/play-merge/catalog-trial/test.py "$PRIVATE_CATALOG"
python3 -IB scripts/play-merge/catalog-trial/test.py "$PRIVATE_CATALOG" --tree "$OVERLAY_TREE"
```

The synthetic run passed 13 expected rejections. The full run verified the signed December 21, 2026 snapshot and passed 105 expected rejections including the 13 synthetic cases. The script uses invented prior versions and a test timestamp floor. It does not read device state or maintain a persistent high-water mark.

## Three separate denials

With the preview tree, 110 negative checks passed. The five extra cases reject an absent source set and a one-byte change to each of four [pinned files](../../scripts/play-merge/update-policy/audit.py). Without the tree, the result labels the server and parser evidence unverified. No output permits installation.

| Operation | Why this trial declines |
| --- | --- |
| Independent catalog updates to Core and Store | Both exceed the project's universal ceilings. The preview also requires Shell as both current and original installer in `PackageInstallerSession.java` lines 4913–4922. |
| Store-origin replacements of Core and Store | Both exceed the historical Store session limits. The preview's ordinary installer denial still applies. This trial excludes equal-version split delivery. |
| Store installing other apps | The [previous manifest review](play-installer-identity.md) found no ordinary install request. The pinned `PackageHooksRegistry.java` returns the default parser. This reason is independent of version limits. |

The fixture checks the companion 1009 manifest and config 170 asset against their earlier pins and matches row 1008 to the local version policy. The Core ceiling dates to [December 2024](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/commit/df181d5892ccef96fcfca14d6d794a3618d24697) and the Store ceiling to [January 2025](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/commit/1cd81d928b7b01a966a53ae6c0da62dab059d34e). [Config 179](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/dfa825dc74281ff8d6db90731f8facb44b3238c9/gmscompat_config#L332-L339) retains both. Metadata cannot establish what a package declares or which signer is installed.

## What is bound together

The [fixture](../../scripts/play-merge/catalog-trial/trial.py) reuses the [pinned key and signature check](../../scripts/play-merge/play-index.py) and requires the exact reviewed signed response digest. It selects stable SDK 36 ARM64 variants assuming system companion 1009. A second SHA-256 commits to the sorted compact JSON projection of this one snapshot. This derived checksum detects selection drift. It provides no additional signature or compatibility attestation.

| Role | Version | English subset including base |
| --- | ---: | ---: |
| Core | 263234035 | 12 |
| Store | 85312740 | 7 |
| GmsCompatConfig holder | 179 | 1 |

The projection includes Owner 0, ABI, SDK, language, assumed companion version, independent catalog origin, channel, timestamp and catalog digest. Each package binds the version, expected current certificate digest from the earlier review, dependency strings and every selected file name, size and SHA-256. Origin and Owner are policy labels. The fixture cannot attest an installer UID, a companion or an installed holder. The upstream signature covers metadata, including advertised digests. [Prior file review](play-config-path.md) and [framework identity checks](play-trust.md) have separate trust boundaries.

Rejections include a newer companion with its corresponding pair, mixed versions, older Store, embedded config 170 in place of the holder, omitted roles, additional GSF, changed dependencies or signer, channel and source changes, every selected file absent or changed, stale metadata, equal-version replay and downgrade of any role. The fixture excludes same-version split changes. A new inventory requires independent review. Do not update the digest from an untrusted observation.

## Why the distinction matters

[GrapheneOS distributes the pair through its App Store](https://grapheneos.org/usage#sandboxed-google-play). Its [Android 16 session policy](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/PackageInstallerSession.java#L4936-L4977) applies the version ceilings to Store-origin updates by default. The project retains a stricter universal ceiling. This experiment changes neither that decision nor Android package checks.

A future channel still needs independently authenticated, fresh sealed files and actual signer histories, complete dependency and installed-state checks, server-side current and original installer attribution, source approval and explicit confirmation for each install. The separate [Store request blocker](play-installer-options.md), companion trust and runtime compatibility remain unresolved. No test here establishes whether Play starts or functions.

## Optional private cache audit

Use the same offline Python environment, a trusted host bin directory containing aapt2 and apksigner with its normal Java runtime, and the frozen tree's SDK tools and JDK 25. Keep both input caches private and unchanged for the entire run. The standard commands above still read metadata only.

```sh
python3 -IB scripts/play-merge/catalog-trial/cache_test.py
python3 -IB scripts/play-merge/catalog-trial/cache.py "$PRIVATE_CATALOG" "$HOLDER_CACHE" "$FROZEN" "$HOST_BIN"
```

Supply direct cache paths without symlinks or parent traversal. The catalog root must contain exactly the two metadata files and two package-name directories, each with one version directory and precisely its selected APKs. The separate holder directory must contain only `base.apk` and `gmscompat_config`. The [cache audit](../../scripts/play-merge/catalog-trial/cache.py) checks the layout before and after verification. This assumes a stable local filesystem. It cannot defend against concurrent substitutions.

The synthetic layout passed with 16 expected path rejections. The private historical cache passed all 20 APK checks. The existing [Google APK verifier](../../scripts/play-merge/play-apks.py) checked the 19 selected files against signed sizes and hashes, API 36 signatures, signer histories, manifest identities, split dependencies and native ABIs. The separate [holder verifier](../../scripts/play-merge/config-candidate/check.py) checked the remaining package, signer and exact code-free payload against the pinned source, using an automatically removed private temporary copy. The wrapper suppresses individual verifier output and returns a generic failure on errors.

The result remains **blocked**. These local file checks supply no installed-state evidence, update authorization or runtime result.
