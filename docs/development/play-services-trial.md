# Two service connections on Android 16

**Experimental.** The RedMagic accepted two independent connections to one synthetic process. Stopping that process invalidated both handles. These results cover Android service lifetimes and disposable identities only. They give no permission to connect a real Core or Store.

## Scope

The [test APKs](../../scripts/play-merge/services-trial/) use public API 36, explicit component names and [bound services](https://developer.android.com/develop/background-work/services/bound-services). Their AIDL names are private to this test. The first call takes two strings and a Binder. The second takes a string, an integer and a string. Both return fixed integers. Neither delivers a real config, callback, Google data or privileged operation. The [upstream contracts](play-services-contract.md) require a separate generation check.

The receiver protects Start with a disposable [known signer permission](https://developer.android.com/guide/topics/manifest/permission-element) and checks it on the method too. The actual [1011 companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/AndroidManifest.xml#L65-L75) uses an internal permission. Lookup accepts binds from other apps but checks each call. The two UIDs have independent test signers. The client has a rotated test key. Both peers check package visibility, UID, the expected package and signing history. A claimed process name or a live Binder cannot prove the calling process. A package snapshot can be filtered or change during a bind.

Both test activities require the launcher to hold DUMP. Neither app requests DUMP, Internet, accounts, storage or any Android permission. The client requests the one custom permission. Neither side starts a foreground service. The client checks the current service metadata and stopped bit before each explicit auto-create bind. A stop racing the check still needs a system-side solution. The [first-start observations](../../scripts/play-merge/sdk-first-start/) explain why a loaded app's flags alone are insufficient.

## Reproduce the build

Create a fresh output name in a private parent directory outside the checkout, frozen sources and Android build output.

```sh
python3 -IB scripts/play-merge/services-trial/build.py "$FROZEN" "$OUT" "$TRIAL"
(cd "$TRIAL" && sha256sum -c SHA256SUMS)
```

The build checks the generated interfaces, compiles against SDK 36, checks D8 references, validates two DEX payloads and verifies all four signed packages. Compiled manifest dumps are pinned after normalizing the exact disposable client certificate. Twelve negative cases change permissions, SDK level, backup, component names, signer or protection level. The four APKs used on the phone and a second clean build passed those checks. The two foreign packages have matching code but a different signer. Keep artifacts from one run together.

## RedMagic 9S Pro results

LineageOS 23.2, Owner unlocked, SELinux enforcing. The trial started at Home. Both package names and the custom permission were absent. Only the temporary packages were installed, stopped or removed. Each installed base APK matched its host hash. The measurements used time-bounded, per-UID result tags. No account, app data, route or root access was required.

| State | Measured outcome |
|---|---|
| Client installed alone | Unresolved. No connection |
| Fresh matching receiver and client | Stopped. No receiver process |
| Explicit Prime, then Run | Both calls accepted once |
| Run with HOLD, stop only the receiver after READY | Both calls accepted once, then both handles dead |
| Run again after stop | Stopped. No receiver process |
| Prime again, then Run | Both calls accepted once |
| Foreign client with matching receiver | Protected bind denied, public method refused |
| Matching client with foreign receiver | Rejected before binding. No receiver process |

The normal and held runs also required a wrong process claim and a wrong package claim to fail before accepting the correct ones. Both test packages and the permission were absent after cleanup. Home resumed with SELinux enforcing.

## Startup limit

The client receives [connection callbacks](https://developer.android.com/reference/android/content/ServiceConnection) on main, calls each service on a worker and has a 15 second watchdog for the activity. That watchdog cannot cancel a blocked synchronous Binder transaction. Both services share a process, so the death test says nothing about surviving partial failure in two processes.

The [1011 framework](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java) can need a service before the application is constructed. Its [binding helper](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/util/SynchronousServiceBinding.java#L158-L261) allows three connection attempts with waits up to ten seconds each. The frozen Lineage ActivityManagerService sets BIND_APPLICATION_TIMEOUT to 15 seconds times the hardware multiplier and accounts for CPU scheduling delay. Replaying a successful foreground bind cannot validate this boot path. Keep the platform path disabled until version pairing, startup timing, revocation and failure recovery are checked in an isolated system image.
