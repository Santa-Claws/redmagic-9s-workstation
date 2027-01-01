# Owner companion identity checks

This is an offline, disabled companion experiment. The Java input is
[SdkIdentity.java.in](../../scripts/play-merge/sdk-identity/SdkIdentity.java.in).
Only that file belongs in the companion source tree as
`app/grapheneos/gmscompat/SdkIdentity.java`. The other files are host tests.

* Call `requireClient(ctx, expected)` inside the incoming Binder transaction,
  before clearing identity or dispatching work. It returns an untrusted ordinary
  client package name or throws. A null expected name permits discovery from
  Binder. Never forward a caller-supplied null where a specific name is required.
  Core and Store cannot fall back to this path. A client result grants no role,
  permissions, service access or proof that the app uses Play.
* `requireRole(ctx, expected)` always rejects. `isEnabledFor(ctx, name)` always
  returns false. Use the companion's own Owner context. Do not substitute an
  arbitrary user ID, cached application info, package ID, or name-only check.
  Android Auto and every other role are unsupported.
* Keep the RPC surface disabled. The SDK has no equivalent of the port's
  framework eligibility decision. Matching metadata can never enable this
  preview. Avoid starting external activities merely because eligibility failed.

The raw UID must be in the Owner application interval for both processes.
The caller must be different from the companion. This also rejects a cleared
Binder identity. Lookup checks UID, both package names, an enabled installed
ordinary app, and excludes suspended, archived, instant, system, updated
system, test-only and debuggable packages. Missing, inconsistent or filtered
results fail closed. There is no SDK proof of every internal privileged flag
or an atomic snapshot across package replacement.

A visible singleton from `getPackagesForUid` can hide peers. In frozen
Lineage's `frameworks/base/services/core/java/com/android/server/pm/ComputerEngine.java`,
`getNameForUid` returns a colon-delimited shared identifier or null for a
shared UID. The helper requires an exact unqualified package name and a null
`PackageInfo.sharedUserId`. The latter reflects installed state in
`parsing/PackageInfoUtils.java` even when a manifest declares an obsolete
shared UID. Recheck both behaviors for any new platform. No expanded package
visibility is requested.

The private snapshot predicate requires exactly one current signer, the exact
ordered SHA-256 signing history from the [APK review](../../scripts/play-merge/play-apks.py)
and the full reviewed version code. Both signed candidates exceed the
[config 170 caps](play-sdk-config.md). Core is 263234035 against 245099999
and Store is 85312740 against 84459999. Lower versions outside the reviewed
snapshot also fail. These checks do not attest installed APK bytes or splits.

## Offline regression

From the repository root with JDK 17+, Python 3.11+, cryptography and the
previously verified private catalog, run

```sh
python3 -IB scripts/play-merge/sdk-identity/test.py "$FROZEN" "$PLAY_CATALOG"
```

The runner checks the catalog signature, snapshot digest, both base APK hashes,
and frozen API and signer tool hashes. It compiles the unmodified helper
against public SDK 36 and executes the same bytecode with synthetic Android
objects and real certificate chains extracted from the authenticated bases.
The 142 checks cover ordinary clients, hidden peers, UID and state mismatches,
signer substitution, malformed histories, caps and disabled decisions. This
does not rerun the full split APK verification, install anything, or test
device visibility or Binder behavior on hardware.
