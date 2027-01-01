# First launch and caller checks on the RedMagic

**Six cases passed on LineageOS 23.2 with two temporary offline apps.** The checks protect the private review exchange. Google Play itself has not run.

## Decision

Respect [Android's stopped state](https://developer.android.com/about/versions/15/behavior-changes-all#stopped-state). [PackageManager.isPackageStopped](https://developer.android.com/reference/android/content/pm/PackageManager#isPackageStopped(java.lang.String)) is public since API 35. On the frozen Lineage build, ApplicationPackageManager calls the system directly. Ask before and after comparing package metadata and file bytes, check the component's flags, and cancel a pending review on package restart or reversal of the stopped state. An unknown answer fails the check. The data-only configuration holder needs no launch.

The two stopped cases look the same to this client. Android's internal never-launched bit was visible to the test operator through the shell. The client makes no decision based on that bit. The experiment treats an explicit opening of the test activity as the only activation step. It does not add a first-run UI to the real companion.

These checks cannot make a user-space lookup and a later bind atomic. Package broadcasts can be delayed. In the frozen framework, ActiveServices retrieves a named service via the PM resolver. ComputerEngine.queryIntentServicesInternal handles explicit components via getServiceInfo. Do not assume an intent exclusion flag prevents a concurrent restart. A real rollout still needs a reviewed launch path.

## Device results

| State before request | Client observations | Receiver |
| --- | --- | --- |
| Newly installed, never launched | Stopped, rejected before bind | No process before or after |
| Opened with Prime | Three consistent snapshots | Connect, read, unbind |
| Simulated change before read | Two snapshots, rejected | Unbind, no transaction |
| Simulated change after read | Three snapshots, rejected | Connect, read, unbind |
| Force-stopped after previous use | Stopped, rejected before bind | No process before or after |
| Opened again | Three consistent snapshots | Connect, read, unbind |

A first attempt rejected the single-APK client before testing the service. PackageInfo.splitNames was an empty array. ApplicationInfo's split fields were null. The single-APK fixture now checks those precise shapes. The checks for real split packages still require their entire expected lists.

## What the trial covers

Run [build.py](../../scripts/play-merge/services-read-trial/build.py) with `--admission` instead of `--session` and the [reader trial inputs](play-services-read-trial.md). The builder signs the receiver first, embeds its exact APK size, SHA-256 and signer in the caller, and verifies the two manifests and DEX inventories. Private signing material stays in a temporary folder. Use fresh output for every pair.

The [adapter](../../scripts/play-merge/services-read-trial/admission.py) substitutes test identities, version, SDK and single-APK layout in private build copies. The caller checks its own UID, main process, package path, installation generation and rotated certificate chain. It reads the receiver's base APK under the caller's own UID. The receiver repeats caller identity checks within synchronous Binder calls. Its one activity requires DUMP from the launcher. Its service requires a declared signature or known-signer permission. Neither application requests a platform permission. No configuration holder is installed. The only reply is the fixed sample.

On the test device we confirmed both package names and their permission were absent before installation. Each installed APK matched the local signed file. The six cases ran under separate ordinary app UIDs. The operator force-stopped only the verified temporary receiver. Both packages and their permission were absent after removal. The trial supplies no real Store or Core identity, full configuration, login, installer access or privilege grant.

## Split caller on Android 16

The second variant uses `--splits`. The caller targets API 37, runs under Android 16 and includes a resource-only feature named `reader`, its `reader.config.arm64_v8a` configuration and base `config.en`. These are signed test manifests with no libraries. No real store package is needed. The base contains all code. The builder verifies the same two-certificate history in every caller APK and pins each complete binary manifest dump.

The two sides retain the original split name, order and install path checks. A separate earlier fixture still rejected every split caller on the first run. Its independent check now requires the same full list. The receiver stays single-APK and pins its caller's certificates. A complete list is necessary but cannot authenticate every byte of a publisher's payload.

With the temporary receiver explicitly opened, we ran six cases in order. We used full installations and replacements of the caller, checked every installed APK against the local hashes and checked that the UID stayed the same. All passed on the RedMagic.

| Caller files | Case | Result |
| --- | --- | --- |
| Base, English, feature | Missing feature configuration | Rejected before binding |
| All four, supplied in reverse split order | Normal | Connect, read and unbind |
| All four | Simulated change before transaction | Unbound without request |
| All four | Simulated change after read | Rejected reply and unbound |
| Base, feature and its configuration | Missing English | Rejected before binding |
| All four, supplied in sorted split order | Restart | Connect, read and unbind |

Android accepted both incomplete sets because these synthetic configurations are optional to the installer. The private reader independently required both. The lab confirmed no test package or permission remained. This result covers PackageManager metadata and lifecycle behavior. Actual Google feature dependencies, resources and native library loading remain untested.
