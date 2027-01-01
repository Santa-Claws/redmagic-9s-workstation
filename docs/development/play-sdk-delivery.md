# Installed configuration holder on Android 16

**Host validation passed. Play remains disabled.** The [existing parser trial](../../scripts/play-merge/sdk-holder-parser/) uses an authenticated APK from its own assets. This experiment selects the separate installed configuration package instead. This host check runs without a device. A [separate Android 16 trial](play-sdk-delivery-trial.md) verified visibility, replacement and rejection with disposable identities. No change is made to the disabled companion, its manifest or its embedded version 170 path.

## Reproduce offline

Use the frozen checkout, stock output and revision 7 host build from the [SDK core replay](play-sdk-core.md). Supply the historical catalog and matching holder cache from [the v179 audit](play-config-path.md), plus an existing private scratch directory outside the repository and inputs. Run from the repository root with Python and its existing cryptography dependency.

```sh
python3 -IB scripts/play-merge/sdk-delivery/check.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The script repeats the signed snapshot and source checks, original parser replay and reviewed method inventory. It then compiles the generated reader and projected parser against SDK 36, runs D8 and TraceReferences, and checks the DEX SHA-256 against `863677764827ef87852f7931ea47b9c6b11bd8b0f68069135e6c68b1e9dd6f5e`. All generated files are temporary.

## Selection and verification

[check.py](../../scripts/play-merge/sdk-delivery/check.py) derives the reader from the pinned [archive verifier](../../scripts/play-merge/sdk-holder/PinnedHolder.java). It replaces the bundled asset entry with [the installed-package selector](../../scripts/play-merge/sdk-delivery/Installed.java.in). The installed and archived PackageInfo share the same checks.

- Only API 36 in user 0 is eligible. Query the fixed package `app.grapheneos.gmscompat.config` in the current user. Require version code and name 179, the pinned single current V2 signer without history, SDK levels 32 and 37, no shared UID, no permissions, no components, no code and no splits.
- Require a distinct, installed, enabled, unsuspended ordinary app UID in the same user. Check the package-to-UID and visible UID-to-packages mappings. Reject instant and system packages. No stopped-state requirement applies to this code-free holder.
- Read only the canonical package-manager base APK path, with no final symlink traversal. The 24,755-byte length and catalog digest must match before archive handling. Reuse the private read-only snapshot, verified signature, archive and ZIP checks, and exact 13,869-byte payload hash. Never load holder code or accept a caller-supplied path.
- Parse the authenticated bytes with the existing diagnostic parser, then repeat selection and compare UID, path, installation time and update time. Return bytes only after all checks pass. Failure yields a generic security exception with no fallback or stored result.

## Evidence and remaining work

The JVM runs the SDK-compiled class files against host Android fixtures. The installed package and archive metadata are modeled. The signed APK, certificate, byte comparisons, parser and file operations are real. The host uses Android's apksig verifier for V2 and rejected an independent one-byte mutation. The parser passed the existing v179 checks and six malformed controls. All 83 selection and delivery failures were rejected, including signer changes at each validation stage, another user, reused or shared UID, splits, truncation, replacement, removal, symlinks and a failed read after prior success. Cache cleanup was checked throughout.

For a future isolated replay, use `generate()` from this script in place of the bundled PinnedHolder source in the holder-parser harness. Keep the adapted parser and call `PinnedHolder.readSnapshot(ctx)` on a worker thread after caller authorization. The diagnostic parser projects companion version 1009. It cannot establish the actual companion identity. Keep the [inert APK](play-sdk-inert.md) unchanged. A separately reviewed active trial would need package visibility for just the holder, an actual compatible approved holder and independent tests of Owner visibility, APK access, PackageManager signing metadata, install, removal and update races. No broad package query is needed by design.

Two lookups cannot create an atomic install transaction. Android may cache metadata, filter UID results or replace a package after the final lookup. The exact APK pin bounds accepted bytes even then. Revalidate on each use and separately gate any future policy application. The historical catalog proves neither freshness nor compatibility with current Core and Store releases. No update authority, permission changes or compatibility rules are enabled.

The [disabled v179 companion build](play-sdk-inert-current.md) now packages the installed-holder reader with both restricted contracts. It has no registered components.
