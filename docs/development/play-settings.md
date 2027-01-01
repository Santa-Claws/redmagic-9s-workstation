# Companion settings isolation

The [pinned companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat/PrivSettings.kt) used one preferences file per namespace and shared observer maps. Its five restricted methods appear in `IGms2Gca.aidl` lines 41–45. In review5, `GmsCompatApp.java` lines 165–269 forward emulated reads, individual writes, DeviceConfig batches and observer registration or removal. This code does not grant access to Android's real system settings.

[settings.py](../../scripts/play-merge/settings.py) replaces only the staged copy. Each method resolves the caller through the existing [role guard](../../scripts/play-merge/Role.kt.in). A verified package name selects its own settings and observer registry. The same package can use multiple processes. Different packages cannot unregister each other's observers, even with the same Binder token. The process admits five distinct owners, matching the production package ID cases in review5 `android.app.compat.gms.GmsCompat.isEnabledFor`. Revisit that cap if those roles change.

## Storage and observer limits

Each owner gets one private device-protected preferences file named `emulated.v1.<package>`. Keys are `namespace/key`. Both segments exclude slashes. A read miss cannot create a file per namespace. No legacy shared values are imported. Data survives a caller reinstall while companion storage remains intact. Device-protected storage may be available before unlocking.

| Limit | Scope |
| --- | --- |
| 64 populated namespaces, 128 keys each | Per owner |
| 1,024 stored keys, 262,144 UTF-16 units across paths and values | Per owner |
| 128 live observer Binder tokens, 64 distinct registrations each | Per owner |
| 128 batch entries, 65,536 combined key and value units | Existing role guard per request |

The writer checks final contents before calling the editor, including null deletions. Quota failures return false without applying any batch entries. Observers receive notifications after successful commits. DeviceConfig batches do not fan out to observers. Requests beyond the observer limits raise a security exception. Duplicate registrations are idempotent. Death recipients are tied to individual registrations. Removal detaches only an existing recipient and tolerates a concurrent unlink. Callbacks use a snapshot outside storage and observer locks. One in-flight event can still arrive after unregister.

## Host verification

Run these steps inside a fresh `companion.*` stage after copying the guarded RPC sources and applying `companion.py` and `pending.py`. The normal build runs the transform once. If the transform has already been applied, run just the second command.

```sh
python3 -I "$here/settings.py"
JAVA_HOME="$orig/prebuilts/jdk/jdk21/linux-x86" bash "$here/settings-tests/run.sh" "$orig/external/kotlinc"
```

A private staged copy passed compilation of the generated storage class against the frozen framework with a stub application context accessor. The [JVM fixture](../../scripts/play-merge/settings-tests/Fixtures.kt) exercises the generated implementation and Binder method bodies using in-memory preferences, synthetic caller identity and fake observer tokens. Coverage includes caller switching, namespace separation, persisted quota checks, whole-batch rejection, null deletion, duplicate registrations, concurrent re-entry during notification, stale death, missing unlink and capacity recovery. The fixture stays outside the application source tree.

**Runtime checks remain open.** Verify actual Binder identity, callback delivery, package reinstall semantics, restart and cold boot, malformed inputs, disk-full behavior and normal Store and Core behavior in a disposable Android installation. SharedPreferences can change its memory cache even when a disk commit fails. These limits bound retained state and callback fan-out. They cannot cap request rate, Binder thread use or storage latency. Review clients which expect shared emulated values before release.
