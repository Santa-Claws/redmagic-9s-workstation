# Store startup and the Android 16 installer

The two historical signed Store clusters pass the Owner provider singleton check. The frozen tiro build selects Package Installer V2 on a normal phone. Both clusters still lack the declaration that V2 checks for ordinary install requests. Launching the Store and getting an install prompt are separate milestones.

## Offline replay

Use the same private inputs as [Core initialization](play-sdk-core-init.md), including the frozen build output containing the generated system partition, the disabled services preview tree and the reviewed 1011 hooks file.

```sh
TMPDIR="$scratch" python3 -IB scripts/play-merge/sdk-store-init/test.py \
    "$frozen" "$stock_out" "$catalog" "$preview_tree" "$hooks"
```

The [replay](../../scripts/play-merge/sdk-store-init/test.py) checks the historical signed catalog at its pinned time, publisher signing history, per-file hashes, ABI and split plan. It reads manifests and disassembles the local Lineage installer without executing Google or installer APK code. No freshness or release authorization follows.

| Signed Store | Selected APKs | Main / background providers | Private singleUser services |
| --- | ---: | ---: | ---: |
| 85312740 | 7 | 6 / 1 | 10 |
| 85354840 | 7 | 6 / 1 | 11 |

Both launcher aliases point to MainActivity. Both declare PhoneskyAppComponentFactory and ClassicApplication. All five explicit uses-library dependencies are optional, including Google's desktop serviceability library. A provider inside queries is a visibility request and excluded from the counts.

## What ran

* The replay extracts the Android methods used by [the Core check](../../scripts/play-merge/sdk-core-init/test.py). With default enabled state, all 14 provider declarations match after unlock and none match before unlock. None requests singleton treatment. The corresponding framework path is ActivityManagerService.java line 4706 and ContentProviderHelper.java lines 1247–1275 under frameworks/base/services/core/java/com/android/server/am.
* ActiveServices.java lines 5163–5173 place the singleton check inside the secondary-user branch. The extracted prefix skips that check for Owner for all 21 private service declarations. A nonzero target user reaches the permission denial with the same synthetic ordinary UID. This tests only that branch after hypothetical service resolution. It assumes no cross-user grant, models the relevant flags and leaves resource-based enablement, service resolution and all later checks untested. Both stock and preview isSingleton methods passed. Four mutated manifest controls were rejected.
* The generated tiro system reports SDK 36.1. In the pinned PackageInstaller.apk, PackageUtil.isVersionTwoEnabled compares against 3600000 and returns true on the supported branch even with the test override clear. InstallStart.onCreate selects InstallLaunch. The extracted Build.parseFullVersion and PackageUtil selector passed 16 combinations of 36.0 or 36.1, phone or three excluded device categories, and override off or on. The Java fixture uses the compiled true flag and synthetic feature responses. Automotive, TV or leanback, and watch are excluded. Actual device features and UI remain untested.

## Remaining launch and install work

The reviewed GmsHooks.java lines 111–123 call PlayStoreHooks.init before connecting. The preview's PlayStoreHooks.java lines 66–71 register internal listeners, including pending user actions. The check never registers receivers or exercises the factory, provider initialization, companion connection, account selection or sign-in. A disposable future launch should first check factory and provider startup, then the companion and pending-action lifecycle, keeping all components in ordinary app sandboxes. No Store-specific singleton adaptation is indicated here.

In frameworks/base/packages/PackageInstaller/src/com/android/packageinstaller, InstallStart.java lines 68–81 forward the caller identity. V2 model files v2/model/InstallRepository.kt lines 272–283 and PackageUtil.kt lines 167–188 check the untrusted caller's declaration before showing confirmation. Both Stores declare INSTALL_PACKAGES, which an ordinary install does not grant. Neither declares REQUEST_INSTALL_PACKAGES. The [separate caller replay](play-ordinary-path.md) covers that rejection. A confirmed installation path remains unresolved. Keep the stock checks and explicit consent intact.
