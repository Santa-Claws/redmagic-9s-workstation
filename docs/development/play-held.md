# Sandboxed Play held changes on LineageOS 23.2

**Decision for the Owner build.** Keep all 51 candidate deltas out of the product. Two paths require a functional replacement before claiming Play compatibility. The library calls private Android APIs from an ordinary app process, and clients load Dynamite code from Play services. Preserve the stock ART trust boundary and keep those paths gated while testing. No native build, policy build, device or runtime test is implied by this audit.

## Evidence and reproduction

Use the frozen source and host-only port stage described in the [merge lab](../../scripts/play-merge/README.md). Run the existing merge checks and then the read-only held-file audit.

```sh
python3 -B scripts/play-merge/test.py "$LAB/port"
python3 -B scripts/play-merge/held.py "$SOURCE" "$LAB/port"
```

Compared the frozen and review5 files byte-for-byte for the [pinned revisions](../../scripts/play-merge/revisions.tsv). The audit checks both sets of SHA-256 digests, membership in the held inventory, separation from the review tree and references from that tree. A clean run matched all 51. Changing the staged ART Android.bp in a scratch copy failed the digest check. Additional edits require re-review. Token counts locate coupled files and do not establish security or runtime behavior.

| Files | Candidate change | Effect of retaining Lineage |
| ---: | --- | --- |
| 1 | system/sepolicy/private/seapp_contexts removes nine privileged package matches | Ordinary Owner apps do not match those isPrivApp=true selectors. Keep the matches for unrelated components. |
| 1 | Shell/AndroidManifest.xml requests UPDATE_AND_INVALIDATE_PERMISSION_STATE | Shell lacks this new cache operation. No normal Play workflow should need the Shell UID. |
| 1 | ApiLint.kt downgrades UNFLAGGED_API from error to info | Unflagged API additions can fail build checks. Preserve the error. |
| 1 | art/runtime/hidden_api.cc classifies library dex locations as platform code | Eligible processes may fail private API linkage when loading GmsCompatLib. |
| 1 | art/runtime/oat/oat_file_manager.cc interprets a synthetic filename as a descriptor | Dynamite clients can hit missing dex files. Loading resources from an FD alone cannot supply executable code. |
| 1 | dalvik_system_DexFile.cc adds dynamic code loading checks and JNI registration | An unimplemented Java native method remains in the review tree. Calling it risks UnsatisfiedLinkError. |
| 35 | 33 other ART native files and two JNI tests add const to method tables | No Play dependency found. Evaluate this hardening separately. |
| 7 | libartservice changes compilation, progress callbacks, jobs and pre-reboot behavior | Retain current dex optimization and update behavior. The new PackageManagerLocal callbacks onBgDexoptCompleted and onBgDexoptProgressUpdate are absent from this target. |
| 3 | runtime/Android.bp keeps debug symbols, profile_saver_options.h disables profile saving, sigchain.cc modifies MTE signal handling | Preserve platform diagnostics, profiling and signal behavior. No demonstrated Play dependency. |

## Minimal changes to the staged source

1. **Keep Google apps outside the system image.** Prohibit system, updated-system, shared UID and privileged Core or Store packages at build and eligibility checks. The staged GmsCompat.isEnabledFor(ApplicationInfo) checks privileged status but does not establish all four exclusions. Keep signature, version and calling UID checks. Leave framework trust and SELinux policy unchanged. Remove Android Auto privilege changes and the unrelated public Telecom permission annotation delta from the core experiment.
2. **Remove the Shell path entirely.** Drop PackageManagerShellCommand's edit-gos-package-state dispatch, GosPackageStatePmHooks.runShellCommand and its command-only helpers. Keep the existing removal of development UID grants. The command calls ed.apply() before invalidation, so a late permission failure would provide no rollback guarantee if a caller gained edit rights. The companion [BaseGosConfigFragment](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat/configui/BaseGosConfigFragment.kt#L143-L152) separately invokes the same API after editing flags. Defer these UI controls and their grant until the server checks companion identity, Owner, approved target and exact flags before any change. The staged service clears identity and toggles package enabled state. Replace that toggle with a targeted cache refresh that preserves the exact prior enabled state even on failure.
3. **Remove the unused native declaration.** Revert the DexFile.java addition and matching libcore/api/module-lib-current.txt entry for enableDynCodeLoadingChecks together. The staged review contains no call and lacks the complete android.ext.dcl.DynCodeLoading implementation. Keep existing read-only dex requirements and avoid exposing these additional controls as functional.
4. **Resolve library access within the framework.** The held hidden API change grants platform domain from a system pathname or a matching substring under /data/app. Reject both special cases. Inspect calls such as ActivityThread, IActivityManager and BinderWrapper in the pinned [library](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/lib/src). Identify blocked references from a user-build dex linkage test. Replace each necessary operation with a narrow framework implementation using the original caller's authority. Do not export raw Binder handles or generic reflection. Retain the two factory library checks and verify its exact release signer before code loading.
5. **Keep Dynamite loading off until the full path is reviewed.** Gate the framework rewrite and proxy publication together with the seven /gmscompat_fd_ references listed by the audit, including bionic and libcore. The held ART loader accepts partial numeric parses, checks only regular file type and takes a fatal error path for some bad descriptors. A regular file alone cannot prove module origin or immutability. FileProxyService currently validates paths under both entire Core data roots before reopening by name. Require a trusted Core publisher, eligible caller, approved module locations, read-only descriptors, validated opened objects and authenticated immutable module content. Scope the handoff to the designated loader. Keep dex verification enabled, close duplicate handles and return a controlled unavailable result on failure. See the [Binder tests](play-binder.md).
6. **Preserve API review.** Inspect framework public, system and module-lib signatures and libcore module-lib separately. Keep implementation details internal. Where a separately built module genuinely needs an interface, use a reviewed feature flag, matching annotations, minimal signature delta and both flag states. Rebuild the affected SDK stubs and consumers. Do not regenerate all baselines to suppress errors.

## Installer trust in the trimmed experiment

Apply this only to a disposable copy of the pinned review tree. Keep the original for the held-file audit and the donor version-map check in `config.py`.

```sh
python3 -B scripts/play-merge/trim.py "$SOURCE" "$COPY" --drop-config-api --dry-run
python3 -B scripts/play-merge/trim.py "$SOURCE" "$COPY" --drop-config-api
```

The trim checks the complete input before writing and verifies the output. The 20-path variant yields digest `27603ecf492680de412d22dde5a85f6fc2f3256e738491e365f75687240b7963`. It removes the three package-specific flag grants for the companion, Settings and PermissionController and both privileged override implementations. Scope and Play Integrity controls have separate storage. Check for existing system-fixed grants before migrating from any earlier experiment.

The donor uses a resource naming `app.grapheneos.apps` to exempt the initiating package from checks. This project ships no such installer. The trim removes the resource, getter, synthetic update owner for installed packages, Global override and donor system-app installer gate. Compared with frozen Lineage, unrelated system and ordinary APK updates retain their normal installation checks. The added session restrictions apply to five targets.

| Target | Added restriction |
| --- | --- |
| Google Services Framework | Deny installation in all APK sessions, including Shell. |
| Play services, Play Store, Android Auto, Pixel Health | Require both recorded original and current installer UIDs to be Shell. No new Shell permissions. In-app installation and automatic updates of these four targets are unavailable. |

The gate ignores initiating package attribution, including null, and client-supplied `params.maxAllowedVersion`. It gives no assurance of a safe APK version or publisher. For lab installs verify every split, version, publisher and provenance independently. `PackageExtInit` uses a certificate allowlist and version floors for Google package IDs. A failed match returns UNKNOWN and does not itself reject installation. Require a trusted server-side policy for supported versions, release signers, rotation and rollback before enabling an update channel. Keep daily use blocked until timely security updates are possible.

Pair the trim with removal of the companion's donor installer query and `app.grapheneos.apps.RpcProvider` call, configuration controls and permission request. The runtime trim does not edit companion sources. Require factory origin and expected signer before parsing configuration or loading code, and fail closed on missing or replaced packages. Apply these checks to each configuration holder independently if the donor hardening configuration ever returns.

An extracted Java model passed 128 host cases using eight targets and all combinations of root, system, Shell and ordinary app UIDs for original and current installers. This only tests the added condition. Test Android attribution, multi-package sessions, transfers and restored sessions separately. Session restoration can reconstruct the original UID from persisted installer state. Check signed updates, invalid signers, null attribution, a same-name installer fixture, disabled compatibility components and ordinary user-confirmed Play installs on a disposable device.

## Reduced runtime for the host build

Run these two stages in order on the disposable copy produced above. Each accepts `--dry-run` before its own write. Use a fresh copy for retries.

```sh
python3 -I scripts/play-merge/appconf.py "$SOURCE" "$COPY"
python3 -I scripts/play-merge/dynamite.py "$SOURCE" "$COPY"
```

1. `appconf.py` yields `ae6385f0d005a42ad702e7f6ca98dd822b36671d642a1058d71d024f7cfeef21`. The donor's `AppCompatConf` resolves a hardening configuration holder by package name. The only staged consumer uses a hardening switch whose change ID remains -1. Neither scopes nor the companion's separate `GmsCompatConfig` requires this reader. Remove the reader, boot initialization, caches, unused helpers and Soong proto and payload requirements. Preserve the parcel layout, default singleton, package IDs and flags with zero compatibility changes. A host Java comparison checked the no-config result for 90 ID and flag combinations plus the singleton.
2. `dynamite.py` yields `414658d32508d42bb158d2577f2431d25d51698b5d1558607cf8f69257b39bfb`. Remove the file proxy publisher, its two client hooks and initialization sites. The framework passes null to the existing nullable Binder argument. Keep the AIDL unchanged. The companion must reject non-null publication, store no proxy, and deny its getter. All staged libcore and bionic files, ParcelFileDescriptor and ApkAssets match frozen Lineage byte for byte. No ART patch, alternate descriptor loader, hidden API exemption or new file access is included.

Expect clients relying on cross-app Dynamite module code, resources or native libraries to fail or use an app-provided fallback. Stock libcore also means no donor list substitution through Arrays.asList and no Play Store notification hook on failed OBB directory creation. Normal flag updates remain. Verify that an untrusted client cannot obtain a descriptor, that denied module loads leave the app and system stable, and that ordinary dex and resource loading still work. The positive proxy tests below apply only if reintroduced.

Host checks matched dry-run, written and independently computed tree digests, rejected a repeated trim, checked for residual loader hooks and compared the 21 restored files against frozen source. These checks establish source content only. Device behavior remains untested.

## Acceptance tests for a disposable target

| Surface | Required observations |
| --- | --- |
| SELinux | Build policy with neverallow checks and run sepolicy tests. On an enforcing user build, verify distinct ordinary Owner UIDs, untrusted_app family process domains and app_data_file data labels with distinct categories for Core, Store and a synthetic client. Check normal and secondary processes after upgrades. Direct cross-app access to private fixtures must fail. No new broad allow rules, permissive domains or root grants. |
| Shell | Confirm Shell lacks the new permission and the new command is absent. Verify denied edits by Shell, arbitrary app, forwarded Binder caller and wrong user leave flags, permission state, enabled state and running package unchanged. Confirm a permitted settings change refreshes only its target, including after restart. |
| ART | Run hidden API enforcement and JNI tests on a production-style build. Verify no elevated domain for ordinary apps or libraries loaded from data. Exercise legitimate Core, Store and client initialization, cold boot, OTA dex optimization and library removal or replacement. Denied library access must avoid a system crash loop. |
| Dynamic modules | Use signed local fixtures with dex, resources and native components. Test proxy death and reconnection, descriptor lifetime and rejection of writable, stale, wrong-owner, unverified, out-of-root and non-regular inputs. Verify ordinary class loading still works and no unrelated process gains file access. |
| metalava | Run API lint and compatibility checks with the stock error severity. A disposable unflagged API addition must fail the check. Compare generated stubs and signature deltas against a clean build. Exercise both disabled and enabled flags with affected module consumers. |
