# Owner Google account setup preflight

The [Java library](../../scripts/play-merge/sdk-account-check/) answers one question. Does an unlocked Owner app see the reviewed Core identity, service declaration and registered Google authenticator together? A positive answer is **advisory only**. There is no launcher, authorization, account lookup, login, binding, network access or persistent state. The daily ROM is unchanged.

## Reproduce offline

Use the frozen Lineage source and the historical [signed catalog](play-config.md) with its reviewed Core base. From the repository root, with Python cryptography and JDK 21 available, run

```sh
PATH="$FROZEN/prebuilts/jdk/jdk21/linux-x86/bin:$PATH" \
  python3 -IB scripts/play-merge/sdk-account-check/test.py "$FROZEN" "$CATALOG"
```

The host verified the historical catalog signature and base hash, inspected the real binary manifest and resources with pinned AAPT2, and read the signing lineage with Android apksig. No Google code ran. The public API 36 build of the library passed **2 matches and 48 refusals** against synthetic Android services. Refusals include wrong user, lock, shared or hidden UID, disabled or mismatched service, registration ambiguity, wrong signing history, metadata loss and modeled changes between reads. The test does not redo the full [split APK audit](../../scripts/play-merge/play-apks.py) or exercise live Android.

## Integration in a future test app

Use `sources.py` → `sources()` to obtain both Java files as a filename-to-text map. Compile together at API 36 and merge the library manifest, which requests visibility of Core alone and no permissions. Call `org.redmagicworkstation.accountcheck.AccountCheck.matchesReviewedSetup(context)` on a worker thread with the ordinary app’s own Owner context. Do not cache the answer. A false result means the match could not be established. Show a generic unavailable state and stop. A true result cannot authorize a request.

- The [identity helper](../../scripts/play-merge/sdk-identity/) supplies the pinned installed-state and snapshot predicates. They require an ordinary sole Owner UID, exact Core version 263234035 and its ordered certificate history including the current signer. This comparison does not grant a role or lift the [config ceiling](play-config-path.md).
- Frozen Android `frameworks/base/core/java/android/accounts/AccountManager.java:620–632` documents the permission-free, visibility-filtered [getAuthenticatorTypes](https://developer.android.com/reference/android/accounts/AccountManager#getAuthenticatorTypes()) API. The library requires one visible `com.google` registration from Core with custom tokens. It returns no descriptions. The server filters by caller visibility in `services/core/java/com/android/server/accounts/AccountManagerService.java:1774–1789`.
- The separate [getServiceInfo](https://developer.android.com/reference/android/content/pm/PackageManager#getServiceInfo(android.content.ComponentName,int)) lookup checks the exact nonexported GoogleAccountAuthenticatorService in Core’s persistent process, its UID, enabled state and metadata resource. In this base, manifest line 7419 references resource `0x7f19000e`, which resolves to `res/G21.xml`. The frozen service lookup checks enabled state and visibility in `services/core/java/com/android/server/pm/ComputerEngine.java:1887–1923`.

The SDK description omits the selected component and UID. Filtered visibility can hide competitors. Repeat lookups can observe cached results or race a replacement. No SDK snapshot guarantees the destination of a later sign-in. A future isolated system test would need to revalidate the actual selected service at the system bind boundary (`AccountManagerService.Session.bindToAuthenticator`), preserve stock result-intent checks and require separate user consent. This preflight proves neither successful Core startup nor sign-in. Store installation remains a [separate issue](play-request-declaration.md).
