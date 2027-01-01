# Owner Play integration checks

The host fixture covers selected compiler and resource boundaries on the frozen LineageOS tree. A bootable target, end-to-end package verification and device behaviour remain untested. Keep the current phone build unchanged.

## Reproduce

Use the pinned stages from the [merge instructions](../../scripts/play-merge/README.md) and the matching original Soong output. STAGE contains the review directory. Run from the repository root.

```sh
bash scripts/play-merge/compile.sh "$FROZEN" "$OUT" "$STAGE" "$SCOPES" "$DONOR_STAGE"
```

The driver checks input digests and sources both wiring scripts after compiling services/core. Both scripts rely on temporary outputs from the driver. Running the snippets alone skips prerequisites.

* `wiring.sh` extends javac coverage to SystemServer, companion and USB services, jobscheduler, media, telephony, telecom, SystemUI, ExternalStorageProvider and SettingsProvider. It uses frozen framework dependencies, services headers and a host-only ICU compilation patch. It regenerates IMediaHTTPConnection from AIDL. With the changed generator, an inherited Proxy class can shadow java.net.Proxy in MediaHTTPConnection. Keep the qualified reference while that generator is staged.
* The bytecode check looks for the SystemServer initializer writes to packageParsingHooksSupplier, packageExtInitSupplier and gmsCompatClientServiceSupplier and references to PackageHooksRegistry.getParsingHooks, PackageExtInit construction and GmsCompatPkgParsingHooks.maybeCreateClientService. These checks detect missing initialization code. Execution order, cache behaviour and linkage on ART still need runtime tests.
* `wiring_settings.py` checks four donor files and the stock Private Space XML before returning an adjusted copy. It keeps Lineage Private Space settings intact, removes the work profile link and limits the experimental Apps entry to Owner. The controller requires an eligible Core package and an exported system companion activity, launches an explicit component in the current user and handles a missing or forbidden target.
* `wiring-settings.sh` compiles that controller against the staged framework and frozen Settings headers. It compiles changed resource files, links with the staged framework and frozen Lineage resources and inspects binary XML for exactly one Apps entry and no dedicated work or Private Space entry. The unsigned temporary resource APK is a test artifact. Full Settings compilation, manifest merging, runtime overlays and launching the companion remain untested.

## Product integration blockers

1. The frozen tiro product inherits device.mk and Lineage common_full_phone.mk. The device and Lineage product definitions lack the companion modules. Stage the reviewed adaptations in a separate source tree and gate inclusion on a dedicated test product. Only after the dependency audit, add GmsCompat to PRODUCT_PACKAGES and check the installed inventory for GmsCompat and GmsCompatLib with the embedded config. Keep Core and Store as ordinary user-installed Owner apps. Exclude bundled Google packages and GSF.
2. Donor GmsCompat Android.bp also requires default permissions and sysconfig files. Omit the fixed notification grant and power-save exemption pending review. Test opt-in notifications, foreground operation and Doze. Audit platform API use, SafeParcel generation, AppSearch dependencies and resource merging in real Soong modules. Avoid unrelated platform API expansion for PackageInstaller or unused filegroups.
3. GmsCompatConfig uses Gradle with SDK 37 and version code 170 in this snapshot. The holder fixture verifies the upstream layout. The temporary companion uses a digest-checked embedded configuration instead. Resolve independent updates, signer trust, version checks and key rotation before deployment. AppCompatConfig is a separate excluded component.
4. Map the donor gmscompat_lib signing alias to a dedicated local release key. Verify the expected factory code, update status and signer before code loading. Do not grant root, shared UID or platform signing to Play apps. Test hidden API linkage under unchanged ART policy. The disabled Dynamite file proxy can limit functionality. See [held changes](play-held.md).
5. Compile the full affected APEXes, framework, global AIDL generator consumers and app modules. Check API surfaces, DEX, SELinux enforcing policy, boot classpath and module compatibility. Include ConfigInfrastructure, StatsD, NFC, Bluetooth, Connectivity and Wi-Fi where affected. Partial permission service and PermissionController compilation leaves navigation and user-facing scope controls unverified. Verify the MediaProvider and ContactsProvider hooks in complete provider builds.

## Runtime gates for a disposable test build

* Check first boot, locked and unlocked Owner, reboot and upgrade with warm package caches. Verify signed package identities and conditional client-service injection. Reject wrong signers, shared UID ambiguity and ineligible users. Check a missing Core or companion and a disabled target.
* Confirm Settings can launch the companion activity protected by SHOW_UI. Inspect the effective permission of the system Settings UID and prove arbitrary apps cannot launch it. Keep the activity gate intact on failure.
* Verify protected SettingsProvider changes cannot reach real secure settings through the compatibility interface. Exercise untrusted document IDs and URI grants through ExternalStorageProvider. Confirm the path conversion gate requires GRANT_RUNTIME_PERMISSIONS. Check revocation and per-UID isolation for contacts and storage.
* Compare the installed platform permission definitions with stock, including RENOUNCE_PERMISSIONS. Review boot logs for linkage failures and SELinux denials. Keep SELinux enforcing and root authorization allowlisted throughout.
