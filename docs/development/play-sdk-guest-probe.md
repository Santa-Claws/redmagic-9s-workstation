# Android 16 provider cold launch in an offline guest

**Android rejected the private single-user provider before application startup.** Both fresh installs of the singleton fixture produced an ActivityManager denial and an AndroidRuntime SecurityException naming the synthetic router, FLAG_SINGLE_USER and INTERACT_ACROSS_USERS. The ordinary private provider initialized and its activity acquired it locally on both cold starts.

The test used an isolated, network-disconnected x86_64 SDK 36 guest in unlocked Owner with SELinux enforcing. Both apps were removed and absence verified. No real Google apps, accounts, data, device or modified framework participated.

## What changed

[build.py](../../scripts/play-merge/sdk-guest-probe/build.py) compiles [one DEX](../../scripts/play-merge/sdk-guest-probe/Probe.java) and verifies all five signed APKs contain those same bytes. The package and private authority names differ for simultaneous installation. One manifest adds `android:singleUser="true"` on the default process provider. Both guard their explicit activities with DUMP for the guest shell. Neither requests permissions. Each build uses a fresh disposable signing key and discards it.

The separate inspector process checks the declared and resolved provider flags, unexported state, default process, Owner UID, private configuration and absence of the cross-user permission before reporting. It never opens the provider. The main activity checks whether provider startup already happened by activity creation, then asks the resolver for a local client. It performs no query or write.

| Test | Inspector | Cold main process |
| --- | --- | --- |
| Ordinary private provider | L PM_LOCAL | L PROVIDER_CREATED then L RESUMED_LOCAL |
| Private single-user provider | S PM_SINGLE | Explicit permission denial, no provider or resume tag |

One rapid repeat of the failed launch produced stale process warnings. We excluded it and repeated from a fresh install. A missing tag alone is inconclusive. Count provider creation per cold launch, since another activity closing can trigger extra resumes.

## Reproduction

Build from the project root with the frozen Android tree and a new private output path.

```sh
python3 -IB scripts/play-merge/sdk-guest-probe/build.py "$frozen" "$out"
```

Use a dedicated offline API 36 guest with a guest-only command wrapper, unlocked Owner, and no existing packages under `org.redmagicworkstation.providertrial`. Copy only the two output APKs into the wrapper's private `/files` mapping. Set `guest` to the isolated wrapper executable. Run each case separately with `kind=local` and then `kind=single`.

```sh
base=org.redmagicworkstation.providertrial
pkg=$base.$kind
"$guest" install --user 0 "/files/provider-$kind.apk"
"$guest" shell am start -W --user 0 -n "$pkg/$base.Probe"'\$Inspect'
"$guest" shell am force-stop --user 0 "$pkg"
sleep 2
"$guest" shell am start --user 0 -n "$pkg/$base.Probe"
sleep 3
"$guest" logcat -d -s TiroProvider:I ActivityManager:W AndroidRuntime:E |
  grep -F -e 'TiroProvider:' -e "$pkg/$base.Probe" | tail -12
"$guest" shell am force-stop --user 0 "$pkg"
"$guest" uninstall "$pkg"
"$guest" shell pm list packages "$pkg"
```

Use a clean guest log window or compare against the pre-launch count to exclude prior entries. Remove the two staged APK copies after the run. The expected final package list is empty.

## Replacing a running package

The same build creates three signed revisions of one additional package with one authority. Versions 1 and 3 declare an ordinary private provider. Version 2 requests the single-user flag. The code, signing certificate and Android UID stayed the same within each run. Both replacement installs used the ordinary installer with no request to keep a process alive.

| Sequence | Result on this API 36 emulator |
| --- | --- |
| Open 1, inspect 2 without launching its main process, open 3 | Two of two runs reached the local provider and resumed |
| Open 1, launch 2 and receive a security exception, open 3 | Three of three runs reported local metadata for 3 but Android cancelled the new main process after about ten seconds |
| Force-stop after the first failed restart and retry | The next launch timed out again |
| Reboot that guest with 3 still installed | The original UID remained and the main process resumed with a local provider |

In the first failure, the old PID was absent from the process list. ActivityManager still logged a previous process association. The frozen Lineage source in services/core/java/com/android/server/am/ProcessList.java checks mDyingProcesses during launch. ActivityManagerService.handleProcessStartOrKillTimeoutLocked cancels a waiting successor on kill timeout. These are useful places to investigate. The observation alone cannot establish why the emulator retained the association or whether this occurs on the RedMagic.

For a separate reproduction, stage provider-swap1.apk through provider-swap3.apk under /files in the isolated guest wrapper. Use a fresh guest log and run the two commands in order.

```sh
python3 -IB scripts/play-merge/sdk-guest-probe/replace.py "$guest" inspect
python3 -IB scripts/play-merge/sdk-guest-probe/replace.py "$guest" deny
```

The first command removes its package on success. The second deliberately exercises the denied launch and returns nonzero if Android cancels the restart. On failure keep the guest for inspection, then uninstall org.redmagicworkstation.providertrial.swap or discard the disposable device. Never use a wrapper connected to a phone. The script checks the guest properties but cannot verify the wrapper's network isolation.

For a future pilot inspect both provider indexes before the first launch. After an update require a new process and a successful provider call. An installer success code and a corrected PackageManager entry were both present in the failed runs.

## Implication

The [reviewed signed layouts](play-sdk-core-init.md) place this provider in Core's main process for the 1011 generation and the persistent process for 1009. The [ARM package scan](play-services-arm-pm.md) retained the flag. This guest reproduces the Android decision for the synthetic main-process layout. The frozen Lineage sources place this decision in ActivityManagerService.java at lines 4706 and 13951 and ContentProviderHelper.java at lines 1247–1275 under frameworks/base/services/core/java/com/android/server/am.

Treat default-process launch as blocked pending an independently reviewed Owner-local provider solution. Preserve Android's cross-user checks. The ordinary fixture is a manifest control only. It cannot establish security or behavior of a metadata adaptation, replacement, a second user, or a real Core launch on LineageOS.
