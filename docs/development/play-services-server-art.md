# Offline ARM64 system server precompilation

[The replay](../../scripts/play-merge/services-server-art/test.py) pairs the [disabled services.jar](play-services-server-jar.md) with its matching redacted boot image. Use the same frozen source and stock intermediates as the [boot image replay](play-services-boot-art.md). The initial boot replay has different framework bytes. Use the **last** private run name printed by [the privacy rebuild](../../scripts/play-merge/services-boot-private/test.py) for `REDACTED_ART_RUN`.

```sh
umask 077
work="${LAB:?}/companion-lab"
python3 -IBu scripts/play-merge/services-server-art/test.py "$LAB" \
  "$work/services-server-jar/${SERVER_JAR_RUN:?}" \
  "$work/services-boot-art/${REDACTED_ART_RUN:?}"
```

Each pass uses one private temporary directory under `$work/services-server-art` and removes it on exit. Allow 160 MiB of working storage, with over 6 GiB free and over 8 GiB available memory at each stage. The test leaves the input jars, ART images, Android build outputs and phone untouched.

## What runs

1. Check the stock Ninja recipe digest, its two generated flag files, the actual dex2oat argument file, the combined server profile, the compiler and profile tool hashes and the ART metadata layout. The recipe is data only. No build script or shell command from the Android checkout executes.
2. Copy 48 boot jars and the installed forms of both split boot image groups into scratch. Check the full image groups including unstripped artifacts. The only replacement on the boot classpath is the verified framework jar. Pin the system server class loader dependency `com.android.location.provider.jar` and both the host and device class loader contexts.
3. Regenerate the application profile with profman. Compile for ARM64 Cortex-A55 using the original speed-profile settings and hard verifier error checks. Keep the recorded command name in the invocation file while executing the pinned binary. Enable warning logs for comparison.
4. Compare the profile, invocation, app image, stripped and unstripped ODEX, and VDEX. Require byte identity to stock before testing the candidate. Check the three OAT dex records against their respective jar entries and reject the stale stock jar when paired with the candidate ODEX.

## Measured result

The stock pass reproduced all six products byte for byte. Both disabled passes completed under the same compiler settings. Pairing an earlier, unredacted boot run with this candidate failed the framework DEX check as intended.

| OAT 265 class status | Stock | Disabled | With refreshed hints |
| --- | ---: | ---: | ---: |
| Not ready (0) | 68 | 68 | 68 |
| Resolved (7) | 6 | 6 | 6 |
| Verified, needs access checks (10) | 56 | 56 | 56 |
| Verified (11) | 5 | 5 | 5 |
| Superclass validated (12) | 2,135 | 2,138 | 2,138 |
| Visibly initialized (15) | 13,366 | 13,375 | 13,375 |

All 15,633 shared descriptors retained their original status. The three removed names belong to generated ProtoLog classes, replaced by three new names. Of 15 additions including those replacements, five reached status 12 and ten reached 15. The script checks the exact descriptor deltas and compares all 15,648 candidate statuses across the two profiles.

### Two stale ART hints

The combined profile matches the concatenation in `frameworks/base/services/Android.bp` lines 470–476. With the original stock hints, profman reports four additional diagnostics for two missing method signatures. The third pass changes only the following entries in a **private copy** of the concatenated profile.

* At `frameworks/base/services/art-profile` line 2389, the implementation moved from `AppsFilterImpl.grantImplicitAccess(IIZ)Z` to `grantImplicitAccess2(IIZ)Z`. Preserve the flags and inline cache hints.
* At line 2717, the long overload of `PackageSetting.setUserState` now takes `android.content.pm.GosPackageState` after the fourth boolean and before the distraction flags. Update that method descriptor.

After these changes all four extra diagnostics disappear. Baseline warnings remain, including 1,078 profman messages, 67 ELF debug location warnings and one ART runtime shutdown warning. The comparison normalizes pointer addresses in six inline cache messages and omits thread priority and timing noise. These two profile edits are candidates for source review before a full build. No optimization gain has been measured.

ART class status describes offline compilation. Some stock classes still require runtime work. The test does not exercise service initialization, authorization, binder calls, profile collection, boot or daily phone behavior. Google Play remains disabled.
