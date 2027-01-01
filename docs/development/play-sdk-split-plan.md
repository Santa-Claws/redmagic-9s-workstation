# First install of Core and Store on Owner

**Historical fixture only. Neither release is cleared for use.** The December 21 catalog authenticated at its recorded time. That does not establish freshness today. The [release guard](play-update-policy.md) stays closed. The [companion and holder requirements](play-config-path.md) remain unsatisfied. The disabled framework preview also rejects both packages from an ordinary installer, including on first install.

## Offline replay

From the repository root, use the private, read-only frozen source, reviewed joint preview tree, historical catalog cache and Lineage host tool directory. Use Python with cryptography and the frozen JDK 21. No APK runs. The temporary Java fixture uses synthetic Owner state.

```sh
PATH="$FROZEN/prebuilts/jdk/jdk21/linux-x86/bin:$PATH" \
  python3 -IB scripts/play-merge/sdk-split-plan/test.py \
  "$FROZEN" "$PREVIEW_TREE" "$CATALOG" "$HOST_BIN"
```

The [existing verifier](../../scripts/play-merge/play-apks.py) checks the signed catalog, exact English subset, APK digests, API 36 signatures, source stamps, signing histories and manifests. The [additional checks](../../scripts/play-merge/sdk-split-plan/test.py) pin the feature and configuration relationships, qualifiers and ELF class, byte order and machine for each packaged native library. Every ARM32 library name has an ARM64 counterpart within its APK.

| Historical package | Minimum / target SDK | Files | Observed configuration |
| --- | --- | ---: | --- |
| Core 263234035 | 35 / 37 | 12 | Base, nine features, English and required xxhdpi split. 43 ARM64 and 14 ARM32 libraries. |
| Store 85312740 | 34 / 37 | 7 | Base, two features, English and three required arm64-v8a configurations, one per module. 10 ARM64 libraries. |

The fixed fixture uses the tiro board default from `device/nubia/sm8650-common/BoardConfigCommon.mk` (arm64-v8a, 460 dpi). The sole reviewed density split includes xxhdpi resources. English is a test choice. No device locale, display override or installed state was read. ELF headers alone cannot establish linker or runtime compatibility.

## Who can request what

A future ordinary installer would need its **own** manifest declaration for `REQUEST_INSTALL_PACKAGES`, effective Android source approval and an explicit Owner request. Keep the same source responsible for its own fresh full-install session per target. Require `USER_ACTION_REQUIRED`, route pending action to Android's installer for confirmation and stop on denial, cancellation, missing confirmation or any verification failure. This replay creates no session. Store as the **target** needs no installer authority. Its [missing declaration](play-installer-consent.md) separately blocks using Store as an ordinary source later.

The host run passed 11 Core and 13 Store assertions. It uses the [existing stubs](../../scripts/play-merge/installer-request/Fixture.java.in) with a separate synthetic API 36 caller. Extracted frozen methods from ComputerEngine and AppOpsService reject a missing declaration, blocked operation or user restriction. After simulated source approval, PackageInstallerSession.computeUserActionRequirement still requires Android user action for each target. Frozen PackageInstallerSession.java lines 4691–4703 reject omission of the base or each required configuration. Dropping English alone passes those two predicates but violates the stricter fixture. The Java harness models the sets from authenticated manifests and treats each base with required types as split-required per ApkLite.java line 219.

The pinned preview's separate PackageInstallerSession.java lines 4913–4922 reject this ordinary source even with approval. Only the rejection predicate runs in the fixture. Production code remains untouched. The replay does not execute PackageInstallerService's install restriction and permissions-result enforcement, the actual Android confirmation UI, verification, dependency resolution, first launch or login. See the [ordinary path](play-ordinary-path.md) for the related caller and session checks.

Before device work, require a fresh authenticated compatible pair and a reviewed dependency plan. Test real denial and cancellation with inert, unrelated split APKs on a disposable test system. Keep the existing guards intact.
