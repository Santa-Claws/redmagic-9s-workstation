# Offline Android 16 Core package scan

The [PM guest](../../scripts/play-merge/services-boot-art/pm-guest/) reproduced the singleton provider metadata from a signed Core cluster on ARM64 ART. Stock `ScanPackageUtils.applyPolicy` leaves `FLAG_SINGLE_USER` set for the non-exported router. The generated `ProviderInfo` retained that flag and its other checked fields across a real `Parcel` round trip. This gives a baseline for comparing a disabled framework candidate. Whether a process can acquire the provider is still untested here.

## Reproduce

Use the same trusted frozen source and matching `tiro` output as the [Binder guest](play-services-arm-binder.md), and the previously verified historical 1011 catalog. The catalog directory must contain `build.gradle.kts`, `metadata.1.0.sjson` and the exact 12 selected APKs under `com.google.android.gms/264032035/`. The test authenticates this fixed snapshot at its reference time. It makes no claim about current release freshness. Keep all inputs and private outputs outside this repository.

```sh
scratch=$(mktemp -d)
python3 -IB scripts/play-merge/services-boot-art/pm-guest/test.py \
    "$frozen" "$stock_out" "$catalog" "$scratch"
```

Run unprivileged. Allow 4 GiB of guest memory plus QEMU overhead and about 600 MiB of temporary disk. The CLI creates a private run folder and removes its generated kernel and initramfs on normal return or exception. Keep any retained logs, generated files and inventories private. The launcher uses TCG, serial output only, a 180-second timeout, no NIC, no monitor, no persistent storage and no host filesystem sharing.

`stage(frozen, out, catalog, work)` accepts resolved paths and a fresh private run directory. It verifies inputs, stages the machine and returns an executor for `boot(execute, work)`. Imported callers own the same directory isolation and cleanup obligations as the CLI. `verify(lines)` checks the captured trace independently.

## What ran

* The host authenticated the historical catalog and checked selected split roles, sizes and SHA-256 values. It checked 319 stock dependencies, including framework resources, `framework.jar`, `services.jar` and Conscrypt, plus separate kernel, init, JNI and fixture DEX pins. The APKs enter the ramdisk as read-only data. No candidate DEX or native library is loaded for execution.
* The stock guest parser read one base and eleven splits through `ApkLiteParseUtils` and `ParsingPackageUtils`. Android verified signing details with `skipVerify` false. The probe checked the three-certificate history, current signer, package and version. It used scan flags zero and confirmed ordinary, non-system, non-platform-signed metadata.
* `PackageInfoUtils.generate` and `generateProviderInfo` supplied the metadata. The probe required one matching singleton router, its exact authority, process, synthetic UID and version, enabled and non-exported state, flags, and absent URI and path grants. It repeated the field checks after parceling and required no trailing bytes.
* The observed trace included `PM SIGNED`, `PM POLICY`, `PM SINGLETON OK`, `PM PARCEL OK` and both children exiting successfully. Offline negative controls rejected a wrong DEX digest, missing Binder replies, missing key PM stages, missing compatibility fallback, missing child success and an injected fatal marker.

## Synthetic boundaries

The launcher places `services.jar` and the probe on the guest boot classpath. Two standalone `app_process64` children run under guest UIDs 10000 and 10001. Only the latter performs the scan. UID 10255, Owner user state, package settings, ABI and timestamps are fixture inputs. The parser advertises no features, no special allowlists and no live platform compatibility overrides.

A fresh binderfs has no Android service manager. The first child supplies a test Binder context that answers only the second child's `activity` and `platform_compat` lookups with unavailable results, then accepts a completion message. It publishes no services. The synthetic property area marks this empty context ready. `SystemConfig` logs an out-of-system-server warning and lacks the normal permissions and sysconfig trees. `AndroidTestBaseUpdater.isChangeEnabled` logs that platform compatibility is unavailable and falls back to the package target SDK. The trace check requires both fallbacks. ART also logs its expected missing boot image fallback.

This is a targeted runtime check. It omits real system-server initialization, persistent package settings, full install and registration, zygote, device SELinux policy, permissions enforcement, process startup and provider acquisition. No phone, account, service installation or permission change is involved.
