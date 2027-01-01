# Ordinary app behavior in the disabled Play preview

Run `ordinary.transform(frozen, before)` after `installer_safety` in a private host staging tree.
For a read-only check with the already transformed input, use
`python3 -IB scripts/play-merge/ordinary.py "$FROZEN" "$STAGE" --dry-run`.
The reviewed input digest was `ebaece6082d48f8d6f52083cc7c5301dc30daf983a60c47fee0db5e59dd65075`.
The result entering the [permission guard](play-permission-guard.md) was `c7ef30cf0e351541e2216a4a1330eb78d0b15edb67d13871f9c4fe2e4a003780`.
The transform checks individual SHA-256 pins, including disabled entry points and parser
defaults. The enclosing pipeline checks the full tree.

## Changes

* Restore Lineage user ID allocation, private profile selection and AppOps persistence.
  The special permission skip-list method still checks INSTALL_PACKAGES. It no longer stores
  state keyed by a reusable user ID. The preview has no supported special runtime grants.
* Restore stock crash and ANR handling, reporting opt-in, receiver selection and parcel layouts.
  ANR traces keep mode 0600. Remove the compatibility crash pre-handler and its extra report
  metadata. Keep the AIDL method shape. The companion now refuses crash forwarding and compiles against
  stock ApplicationErrorReport without the extra applicationInfo field.
* Use stock package cache initialization, optional cache directory and package cacher.
  Remove forced cache deletion, early derived-field calculation, provider authority rewrites
  and shortcut target changes. Keep the stock missing-component error even if a caller supplies
  the donor skip flag. The disabled parser uses default extensions. Enabling package-specific
  extensions later requires validating parcel round trips and invalidation across upgrades.
* Keep scope delivery through the package manager. Bind arguments use the Binder caller's
  user and app ID, an installed and visible package with a parsed APK, and matching full UID.
  The caller receives only the existing filtered package state. The fixed-size flags array
  stays zeroed so binding cannot select location translation or special permission hooks.
  Packages sharing a UID still share Android's security boundary. Storage scope delivery
  remains wired. Contact scope enforcement needs separate provider validation.

## Validation

The host audit compared all eleven full restores with frozen sources and rejected a
single-byte mutation in each of twenty pinned inputs. A temporary Java fixture compiled
the extracted bind method against local test doubles. The matching secondary-user UID
received a filtered sentinel and ten zero flags. Null, empty, unknown, hidden, uninstalled,
wrong app ID, same app ID under another user, missing app info and missing parsed package
all returned null before filtering. Staged source searches found no remaining trace-path
parcel references, crash-report applicationInfo assignment or dummy cache-directory helper.

These are host checks only. Before deployment, compile framework, services and companion
together, exercise crash and ANR report opt-in, compare cold and warm package scans,
verify scope state across reinstall and user removal, and test app startup with and without
scope restrictions. A failed or missing bind must never grant access to restricted data.
