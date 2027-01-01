# Disposable installed-holder trial

This tests the [installed reader](play-sdk-delivery.md) with two ordinary test identities on API 36, user 0. Play stays disabled. No production package is signed or installed. The synthetic holder contains public configuration bytes, no code, no components and no permissions. The reader has one explicit activity, no permissions and one exact package query. It ignores caller data and extras, never scans package inventories and only displays an aggregate result. Anyone can explicitly start this temporary activity. Remove both packages after testing.

## Observed on the RedMagic 9S Pro

On January 1, 2027, LineageOS 23.2 / API 36 in Owner returned all seven expected results in the table below. The first install and exact restoration both passed. Changing one payload byte under the same signing key, bumping the version, and substituting another signer all produced a denial. The missing package was reported as unseen before installation and after removal.

The host and laptop verified the batch checksums. Each installed APK matched its expected hash before the next step. Both test names were absent before and after the run. The temporary copy on the laptop was removed. The phone returned to Home with SELinux enforcing. No production package, network grant, root grant or phone setting was involved.

This verifies sequential replacement and visibility using one package query. Android restarted the reader for each measurement at our request. A package change during an in-flight read and cached state in a long-lived process still need testing.

## Build offline

Use the same local inputs as the installed-reader replay plus Python cryptography. Choose a fresh destination inside private scratch with mode 0700.

```sh
python3 -IB scripts/play-merge/sdk-delivery-trial/build.py \
    "$frozen" "$stock_out" "$joint7" "$catalog" "$config_cache" "$scratch/batch"
(cd "$scratch/batch" && sha256sum -c SHA256SUMS)
```

The builder replays the original host controls, then changes only trial pins and packaging expectations in a private copy. It substitutes the synthetic name, trial certificate, exact signed APK hash and length, SDK target 36 and three ZIP entries. The activity uses the same fixed holder name as the reader. Payload hash, version, owner, before/after identity checks and parser stay intact. The signed test holder is built from the authenticated public v179 bytes, never by re-signing the original APK. Treat all outputs as private and disposable. Each batch uses three distinct fresh signing keys in private temporary storage, removed on normal exit. A rebuild cannot update an earlier batch.

Host checks cover SDK compilation and D8 references, APK contents, manifest surface, alignment, independent V2 certificate verification, 83 delivery rejection cases for each reader, six parser controls, and sequential use of all four signed holder variants in one modeled context. This tests actual bytes and signatures with modeled Android metadata. Real Android visibility, package installation and lifecycle remain unverified until separately measured.

## Optional device procedure

Use one explicitly selected approved API 36 test target with user 0 unlocked. These instructions assume a single target. Check both exact names are unused on the target before installing anything, including across users. Abort on ambiguity. Use one verified batch throughout, with no downgrade, permission grants, security overrides, role settings or debugging exceptions.

```sh
r=org.redmagicworkstation.deliverytrial.reader
h=org.redmagicworkstation.deliverytrial.holder
component="$r/org.redmagicworkstation.holderparser.Run"
adb install --user 0 reader.apk
```

After each step below, including the initial reader install, start a fresh measurement. Wait up to 15 seconds for the on-screen status or read just the targeted activity's aggregate status. Never rely on an old activity or an unfiltered dump.

```sh
adb shell am force-stop --user 0 "$r"
adb shell am start -W --user 0 -n "$component" -a "$r.RUN"
adb shell dumpsys activity "$component" | grep -Eo 'DELIVERY_TRIAL (PENDING|UNSEEN|DENIED|PASS|FAIL)$'
```

| Step from the batch directory | Expected | Purpose |
|---|---|---|
| Reader alone | UNSEEN | Missing or invisible holder |
| `adb install --user 0 holder.apk` | PASS | Two authenticated reads, parser checks and malformed controls |
| `adb install --user 0 -r changed.apk` | DENIED | Same signer, version and size with one changed payload byte |
| `adb install --user 0 -r holder.apk` | PASS | Recover with the exact pinned package |
| `adb install --user 0 -r update.apk` | DENIED | Same signer and bytes of configuration with version 180 |
| `adb uninstall --user 0 "$h"` | UNSEEN | Removal |
| `adb install --user 0 foreign.apk` | DENIED | Same name and version with an unrelated test signer |

Stop and clean up on any mismatch, installation error, timeout or ambiguous result. DENIED means visible but failed authentication or read. It alone cannot diagnose which gate failed. An installation rejected by Android is not a reader rejection. These sequential checks measure fresh selection after changes, without claiming atomic updates or in-flight invalidation.

## Cleanup

Remove **only** the two disposable identities installed by this run. Skip any package already removed. Verify absence for both with targeted `adb shell pm path --user 0` checks. No reboot or persistent service is needed.

```sh
adb uninstall --user 0 "$h"
adb uninstall --user 0 "$r"
```

[The follow-up trial](play-sdk-delivery-live.md) keeps the same reader process alive and replaces the holder during an authenticated read.
