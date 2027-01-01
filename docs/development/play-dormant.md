# Disabled Play overlay audit

This transform is for an isolated host preview with **no companion or library configured**. The disabled trust policy prevents code loading and RPC. On its own it leaves system-server policy, package parsing and parts of Settings active. Keep all intermediate trees off devices. The transform rejects any other library policy, including factory and test pins.

## Reproduce on a disposable copy

Start with the reviewed merge and apply the config-API trim, appconf, dynamite, authority, owner, proxy and default trust transforms in order. Use a separate copy with no hard links. From the repository root run

```sh
python3 -I scripts/play-merge/dormant.py "$FROZEN" "$REVIEW_ROOT" --dry-run
python3 -I scripts/play-merge/dormant.py "$FROZEN" "$REVIEW_ROOT"
```

Alternatively call `dormant.transform(frozen, before)` with a frozen source root and a relative path to bytes mapping. It returns a new mapping. Apply the result over fresh frozen inputs, discarding any earlier overlays. The transform removes donor-only files. Copying the remaining files into a previously overlaid tree would leave stale code behind.

The baseline trust output `0c921ae8dec22e95c57c72b4893188451b3dca473c7d8ca4024bf11cd6703932` yielded `9e81f595c3becaeddeed8bfdd4b51815537215c515b2f85bd99df509a40cf1f1` in the isolated run. These are sorted review-tree digests. Independent transforms elsewhere will change the combined digest. The script pins each input it consumes and each frozen replacement. Its caller must validate the complete input and output.

## Behavior restored

* Factory reset protection stays exactly as implemented by frozen Lineage. The entire persistent data block service must match the frozen source.
* The stock foreground-service permission decision, activity resolution by caller UID and device identifier checks are restored. A messaging app's identifier access cannot serve as authorization for Play services through the removed donor change. Ordinary apps retain Lineage's process property selection. The package-state callback for scopes stays in place.
* Package visibility retains Lineage's DeviceConfig listener and original rules, including the pre-existing microG check. The local `grantImplicitAccess2` spelling matches the reviewed callers. The disabled overlay adds no always-visible Play role.
* Static Play checks return false even when called from system services. Initialization assigns no role and loads no client. Package hooks return their default instances. Metadata cannot inject a client service. The service factory defers to the app. The parser retains normal certificate collection, shared UID and declared-code handling. It skips the additional extension identity and source-stamp scan. The provider hook no longer hides a licensing provider.
* The companion gets no package-state registration. The removed Integrity feature gets no state grants. Storage and contact scope registrations are unchanged.
* The donor Play Integrity activity, SPA app-info changes, controllers and resources are removed from Settings. The existing Owner XML entry, label and independently maintained controller remain. The disabled framework answers false to its Play availability query.

## Validation and boundaries

Host checks exercised all 47 input pins with one-file mutations, checked frozen replacements and preserved paths, parsed the resulting Settings XML and verified the post-write digest. A temporary copy of the Java identity fixture retained all package ID assertions and required both privileged and unprivileged role decisions to be false. It passed in simulated user and debug modes. The regular positive identity fixture belongs before this transform. Neither fixture validates Android APK signatures or a live package scan.

This is a targeted restoration. Other changes to the package-state API, provider scopes, package parser cache, user management, error reporting, installers and the Binder generator require separate review. Keep the isolated graph, service compilation, resource link and permission checks mandatory before considering a test product. A future enabled path needs its own package-scan policy and tests, including absent or stale components, ordinary clients declaring Google metadata, package visibility, normal service creation and package updates. Preserve the stock protection and permission checks independently of any future Play enablement.
