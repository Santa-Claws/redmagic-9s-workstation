# Checking live GmsCompat 1011 sources and catalog drift

The January 1, 2027 19:08 UTC check found **no ARM64 Android 16 Core release under the project's limit**, even allowing any companion version and ignoring dependency checks. All Core and Store variants in this signed catalog are stable. The sole under-limit Store candidate, 84251530, depends on Core.

## What can be paired

The [production catalog](https://apps.grapheneos.org/metadata.1.0.sjson) passed the [existing signature verifier](../../scripts/play-merge/play-index.py) using [GrapheneOS AppStore's pinned public key](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/build.gradle.kts). The catalog is still dated December 21, 2026, timestamp `1797878545`. Rereading the same signature provides no newer freshness evidence. Keep the separate [checkpoint](play-catalog-checkpoint.md).

Assuming an enabled system companion 1011, the catalog's static rules admit Core 264032035, Store 85354840 and the sole holder 179. The holder still needs to exist as a separate authenticated package. Both [17](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/6eb7e619e22b067af3689fce3ea6768ada790500) and [17-qpr2](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/1e9a6448477e0b2ec4462fe3f96138bb4d94a85c) declare companion 1011 and holder 179. Relative to [the initial 1011 release commit](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/compare/ec7666502af6011bc3ed0356fa34746bde8e230e...1e9a6448477e0b2ec4462fe3f96138bb4d94a85c), both branch heads retain the parser blob. Their configuration matches the previously authenticated [holder payload](play-config-path.md) byte for byte. Outside CI, holder build files and the payload, the only changes are three location source edits and removal of LocationFudger.java. Pin source revisions independently of versionCode.

The [1008 row](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/1e9a6448477e0b2ec4462fe3f96138bb4d94a85c/gmscompat_config#L332-L339) applies to 1011 in the [parser replay](../../scripts/play-merge/sdk-release-policy/README.md). Core 245099999 and Store 84459999 remain the local ceilings. The [Android 16 upstream check](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/PackageInstallerSession.java#L4936-L4977) concerns Play-origin updates. The [local policy](play-update-policy.md) deliberately applies these limits more broadly. Catalog eligibility alone cannot qualify the port, establish runtime compatibility or authorize installation.

## Recheck

Run from the project root with Python 3.11+ and cryptography.

```sh
python3 -IB scripts/play-merge/catalog-current/check.py --online
```

This optional diagnostic reads bounded HTTPS metadata and source from GitHub and GrapheneOS directly in memory. It uses no account, writes no checkpoint and downloads no packages. GitHub's tree inventories supply file identities over HTTPS. Only the catalog carries the signature checked here. A zero exit reproduces the recorded blockers. A changed head, snapshot, unavailable server or failed check requires investigation. Review new inputs independently before revisiting pins.
