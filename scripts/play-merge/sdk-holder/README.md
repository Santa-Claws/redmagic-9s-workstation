# Verify a configuration archive offline on Android 16

Use this diagnostic to check whether the platform can authenticate the [179 holder](../../../docs/development/play-config-path.md) as a private file. The outer activity only recognizes one reviewed snapshot. Nothing in the configuration runs. The test never installs the inner package.

## Build

Use the frozen Android tree and the private catalog and cache directories described in [Offline reproduction](../../../docs/development/play-config-path.md#offline-reproduction). The builder runs the same signed catalog, publisher, manifest and reviewed source checks before embedding the archive. Use a fresh file outside the checkout.

```sh
set -eu
umask 077
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-holder/build.py \
  "$FROZEN" "$CATALOG" "$CACHE" "$SCRATCH/holder-trial-unsigned.apk"
```

Two builds with the reviewed inputs produced unsigned SHA-256 `9b6573deaf5d3fcfe104694d2b51181d003ae6a99b49876c2ee03b5220857c8b`. Keep all inputs, keys and APKs local.

## What the device checks

The activity checks the size and SHA-256 of the asset before writing it to a read-only private cache entry. Android's [getVerifiedSigningInfo](https://developer.android.com/reference/android/content/pm/PackageManager#getVerifiedSigningInfo(java.lang.String,int)) must verify the APK with the exact v2 scheme and a single pinned publisher. The package archive reader must agree on the signer, package, versions, SDK levels and code-free manifest. This snapshot has no key rotation, components, permissions, splits or shared UID. Both the archive and the configuration have independent length and digest pins. The activity deletes the private file on exit from the check and requires two consistent reads of the expected version map. It accepts no caller-provided paths or bytes.

To reproduce on an approved test device, check that both `org.redmagicworkstation.holdercheck` and `app.grapheneos.gmscompat.config` are absent. Sign only the outer trial with a disposable key, verify its signature, payload and empty permission list, and install only that trial for Owner. Check the installed APK digest before launching the explicit activity `org.redmagicworkstation.holdercheck/.Run` with action `org.redmagicworkstation.holdercheck.RUN`. Read its result on screen or from that activity's dump. Force-stop the trial, repeat, then remove it and check both package names are absent.

On 2027-01-01 the RedMagic 9S Pro running LineageOS 23.2 returned `HOLDER_TRIAL PASS` at first launch and after process termination. Both packages were absent at cleanup and SELinux remained enforcing. This verifies offline archive handling only. It establishes no update channel, rollback defense, runtime policy compatibility or Play support.
