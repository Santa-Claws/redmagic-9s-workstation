# Owner explicit sharing trial

**Passed twice on Android 16, Owner, SELinux enforcing.** This trial tests one temporary read grant between two ordinary apps with different Owner UIDs. The [Photo Picker trial](media-trial.md) instead uses a system picker, images and MediaStore on an empty emulator. This pair never opens a picker, writes media or requests permissions. All payloads are short constants generated in memory and returned through pipes.

## Phone result

Two independent installs of the corrected pair passed on LineageOS 23.2. Both APK hashes matched on the device each time. The grant exposed exactly the intended bytes. Neither the adjacent item nor the child opened. Write and persist attempts were denied. The same reader lost read access before finishing. Both apps were removed after each run and a package recheck found neither. No personal content participated.

An earlier build stopped at the shared intent check before testing access. The corrected build sends each anonymous callback as a platform ResultReceiver via its parcel constructor. Only the sender has the application-specific subclass. This also avoids treating a failed callback delivery as proof of a denied read.

These results support explicit sharing of a single item. They do not establish how Instagram handles a share, whether it copies the data, or how the Android picker and contacts provider behave. Revoking access cannot recall copies or necessarily close an already open descriptor.

## Replay offline

Use the reviewed read-only Android tree and its matching stock build output. Choose a private temporary directory outside this checkout.

```sh
TMPDIR="$PRIVATE_LAB" python3 -IB scripts/privacy/share-trial/test.py \
  "$FROZEN" "$STOCK_OUT" --output "$PRIVATE_LAB/pair"
```

The destination must be new. Omit `--output` to discard both APKs. Each run signs only this pair with a fresh temporary key and deletes the temporary workspace on normal exit. APK hashes change on each build. Never mix runs or publish these artifacts.

The JVM checks exact paths, bytes, mutations, wrong markers, truncation, trailing data, unexpected open success and failure handling. SDK 36 compilation, D8, public SDK TraceReferences, compiled manifest checks, alignment, signature verification and signer equality run locally. These tests cannot prove Android caller identity, grant enforcement or timing.

## On Android 16

1. Select one API 36 device and Owner user 0. Confirm both `org.redmagicworkstation.share.reader` and `org.redmagicworkstation.share.donor` are absent. Stop on a collision. Install the freshly verified Reader.apk and Donor.apk for user 0 only, without replacement or any permissions.
2. Open **Tiro Share Donor**. The exact component is `org.redmagicworkstation.share.donor/org.redmagicworkstation.share.Donor`. A targeted `dumpsys activity` for that component should show one `SHARE_TRIAL READY` row with a random process token and `peer=-`. Filter to that row on the device.
3. Tap **Run one synthetic sharing test** once. Keep the screen unlocked and the task in front. Wait up to 20 seconds. Only accept `SHARE_TRIAL PASS` in the same donor process with a distinct peer token. Compare tokens in memory and record only the outcome. The apps emit no logs. Android may log denied synthetic opens.
4. Remove both newly installed packages after the trial, including on failure. If interrupted, discard the run. No session should need a permission prompt or root.

A failure row includes the donor stage and reader result when available. Result 1 means caller verification, 2 launch data or baseline shape, 21 reader continuity or grant flags, 22 clip item, 23 reply handle, 3 prior persistent access, 4 main URI, 5 sibling, 6 descendant, 7 persistence attempt and 8 revocation callback. Zero indicates cancellation and −1 with failure means donor-side validation failed despite a reader success result.

## What a pass establishes

The donor ignores external input and only launches a fixed explicit reader after a button press. Each side checks the other package and signer. The reader checks both the result recipient and Android's initial caller, including the shared launch UID. Only this reader can open the donor's nonexported provider through a grant.

* The first launch carries no grant. The reader checks that read and write access are denied for all three markers.
* The second launch in the same reader process carries only `/one` in ClipData with the read flag. The reader checks exact bytes and EOF, denied writes, denied reads of `/two` and `/one/child`, failure to persist the grant and an empty persisted list. Each scope check combines `checkUriPermission` with actual open attempts. A negative open requires a plain SecurityException. Provider failures and missing descriptors fail the trial.
* The reader asks the donor to revoke access through a private result callback. After acknowledgment the same activity repeats every denial check **before finishing**. The donor compares both reader process tokens. Ending the task or replacing the process cannot stand in for this check.

The donor uses `Context.revokeUriPermission(Uri, int)`. Android 16's `frameworks/base/core/java/android/content/Context.java` lines 7450–7497 explain why the package-specific overload misses activity grants. The broader overload can revoke matching descendants across recipients, so this trial uses only its own synthetic authority. A pass concerns fresh opens. It says nothing about copied data, open descriptors, third-party app behavior, Storage Scopes or media library access.
