# Re-evaluating the disabled source groups in Soong

This host check executes the frozen Android 16 Soong filegroup implementation and Blueprint parser on the [staged framework and services inputs](play-services-platform.md). It asks whether the build system discovers the same files we previously passed to the targeted compilers.

With the pinned read-only snapshot mounted and the stock output available, use the directory containing the platform stage's `inventory.json`, `groups.json` and `tree/`.

```sh
python3 -IBu scripts/play-merge/services-rediscovery/test.py "$lab" "$stage"
```

The runner verifies the 157 staged files and original inputs, checks the recorded product flag for network security configuration, and extracts ten complete filegroup definitions from six pinned Android.bp files. It builds the Go fixture against the local workspace with the frozen compiler, module downloads and toolchain switching disabled, and a disposable private cache. The frozen source and toolchain remain trust inputs. The test has no signing, installation or activation step.

## What passed

Soong evaluated the stock and candidate source names in its in-memory filesystem. All five ordered lists agreed with the stock graph and independently computed platform-stage expectations. Synthetic consumers in the appropriate packages received those same lists. The service groups retained the correct Java-relative paths. A consumer outside the permitted package failed with the expected visibility error.

| Source group | Stock | Disabled | Added |
| --- | ---: | ---: | ---: |
| framework-core-sources | 5908 | 5968 | 60 |
| services.core-sources | 1962 | 1982 | 20 |
| services.core-sources-am-wm | 414 | 415 | 1 |
| framework-pm-sources | 208 | 214 | 6 |
| framework-pm-service-sources | 240 | 257 | 17 |

The last two groups overlap the first three. All 81 added Java or AIDL paths were accounted for. Both framework totals include four dependency markers, one each for the message queue, ranging initializer, anomaly detector initializer and system features generators. The markers test dependency forwarding only. They are never passed to a compiler. The NFC and network security groups use their actual definitions.

## Limits

This exercises file discovery, exclusions, module references and visibility. It uses filenames for source inputs and small synthetic filegroup consumers. It does not evaluate the generator implementations, Java module variants, AIDL compiler actions, hidden API packaging or the full product dependency graph. The ART profile edit is covered by stage verification only here.

A full product graph exceeded this task's 750 MiB scratch budget. The local Ninja output alone occupied about 2.1 GiB. The focused check ran in temporary storage and removed its cache on exit. A separate clean product build remains necessary before image testing.
