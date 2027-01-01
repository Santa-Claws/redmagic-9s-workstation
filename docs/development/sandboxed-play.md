# Sandboxed Google Play on tiro

**Design proposal for LineageOS 23.2, Android 16.** No Play port has been tested on this build. The goal is the official Play Store, sign-in, installs, updates and push delivery in a dedicated Android user. Keep the owner independent of Google. A custom ROM with an unlocked bootloader and root cannot offer the same security guarantees as a supported, locked GrapheneOS device.

## Where apps live

| Space | Contents | Boundary to verify |
| --- | --- | --- |
| Owner | Phone, SMS, contacts, photos, trusted apps and existing desktop controls | No Play services, Store or Google account. No automatic sharing into other users |
| Play, a full secondary user | Google Play services, Play Store and only apps needing them | Separate lock, account and app data. No root, telephony sharing, accessibility automation, shared files, or desktop bridges |
| Optional additional user | Apps that should be kept apart from the first Play group | Separate app data. Install Play here only if needed. Reusing an account links activity |

Use Android's per-app UID sandbox inside each user. Apps in the same user can communicate through exposed interfaces, including Play APIs. A Store app that depends on Play must run alongside Play. An app installed for multiple users can share the same package version. Test update effects across users. Separate users still share the kernel, radio, system services and device network. Root, privileged software and ADB are trusted across these boundaries. Hidden directories provide no access control.

Start with a full secondary user because the owner runs a root-capable Linux environment and an accessibility mapper. Stop the Play user explicitly to end its session and verify that its processes exit. Switching back alone may leave it running. Expect push delivery to stop while stopped. Test incoming calls and owner notifications before relying on it. Android [multi-user support](https://source.android.com/docs/devices/admin/multi-user) varies by device.

For app drawer convenience, evaluate [Private Space](https://source.android.com/docs/security/features/private-space) second. Locking stops its apps. Test the launcher's lock controls, accessibility exposure while unlocked, VPN routing, picker and share flows. A managed work profile adds a policy controller and cross-profile policy to audit. Neither option supplies Play compatibility.

## Why this needs ROM work

[GrapheneOS's guide](https://grapheneos.org/usage#sandboxed-google-play) describes ordinary, unprivileged Google packages plus OS compatibility code. A profile by itself cannot provide that code. Standard privileged GApps, a root module installing system Google packages, and microG each miss part of this requirement. Installing a helper APK alone is insufficient. The [older Lineage port](https://github.com/fireclaw722/Lineage-GMSCompat) targets Lineage 21 and is useful for its dependency history only. No verified ready-to-flash tiro 23.2 port was identified.

## Implementation order

1. **Record the baseline.** Run the probe below. Confirm Settings can create a full secondary user, then use synthetic files and contacts to test separation before adding any account. Inspect Magisk multiuser policy and check that the mapper, terminal, desktop helpers and privileged grants stay out of the new user. Check loopback listeners, abstract sockets, shared mounts and exported launcher intents with Linux both active and stopped. A localhost-only service can still need authentication. If the secondary user can control a privileged helper, fix that first.
2. **Build an isolated source experiment.** Freeze the actual signed build manifest, device patches and toolchain. Compare its framework revision with this [Android 16 QPR2 upstream manifest](https://github.com/GrapheneOS/platform_manifest/blob/337c309956cf5338589b96275ef38d16425c3cd1/default.xml). This historical snapshot identifies projects, not a current security baseline. Pin compatible immutable commits and review subsequent security fixes before deployment. Track paths, licenses, dependencies and local diffs. Avoid importing Pixel hardware, bootloader or vendor changes.
3. **Port the compatibility layer behind a build option.** Trace framework startup and package identity checks, package visibility, permissions, Binder exception handling, installer sessions, background jobs, notifications and location routing in frameworks/base. Audit dependencies in PermissionController, PackageInstaller, Settings, product configuration and SELinux. Bring up [GmsCompat](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat), AppCompatConfig and the matching external configuration artifacts. Separate trusted OS helpers from Google UIDs. Require the correct package and signing identity for every specialized path, enforce the calling user, and test a mismatched signer. No blanket permission grants, signature spoofing, privileged Google packages or SELinux relaxation.
4. **Solve distribution before login.** Audit the upstream App Store client, repository eligibility, config signing keys and update chain on a downstream ROM. Do not assume GrapheneOS infrastructure will serve this build. Require a reproducible, authorized source for complete Google-signed split packages and validated signer lineage. Keep proprietary binaries out of Git. For a fresh install target Play services and Store together. The upstream guide describes Google Services Framework as a legacy dependency. Track [GmsCompatConfig updates](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/releases) independently of full OTAs. Block rollout if configuration and Google app updates cannot be maintained.
5. **Test away from the daily phone.** Build a disposable ARM64 virtual Android target first. Use a test account only after isolation checks. Verify Store login, install and update a free app, rejection of unauthorized installs, app uninstall, notification delivery, permission denial, reboot and session stop. Verify missing permissions fail safely. Exercise a Play update and a config update. Virtual results cannot prove hardware integrity, telephony or DRM.
6. **Stage a separately approved device trial.** Review the signed OTA diff, security levels, recovery and exact matching boot images. Preserve signing continuity, verified backups and a tested recovery route. A previous build may reject newer app data or rollback indices. Never assume a downgrade works. No flashing, wipe, slot or boot-security changes are part of this plan. Retest calls, SMS, data, IMS, battery, triggers, slider, audio and Linux coexistence for 72 hours. Record Play Integrity, payments, banking and DRM individually. Store login alone proves none of them.

## Read-only probe

From the repository root, with one phone selected via ANDROID_SERIAL, run

```sh
adb shell -T sh -s < scripts/diagnostics/play-boundary.sh
# After creating a user, substitute the actual numeric ID for 10.
adb shell -T sh -s 10 < scripts/diagnostics/play-boundary.sh
```

The initial tiro check found SELinux enforcing, four supported switchable users and all three Google packages absent in owner. The private profile type was enabled. Launcher behavior remains untested. After porting, expect only the secondary user to have Store and services, with neither SYSTEM nor PRIVILEGED flags. The probe is a screening check. Independently review runtime grants, app-ops, roles, system allowlists, cross-user permissions, SELinux domains and actual data access. Use dummy contacts, media and clipboard markers in both directions. Verify the owner has no Google account or Google processes after reboot.

## Follow-on privacy features

Prioritize [Network permission, Storage Scopes and Contact Scopes](https://grapheneos.org/features/) as separate changes. First inventory existing Lineage controls. Test network denial over IPv4, IPv6, DNS, VPN and localhost, including indirect access through cooperating apps. For scopes, start with Android pickers and denied broad permissions, then review framework, provider and permission UI changes needed for per-app selected views. Test revocation, reboot and updates. Evaluate location redirection and USB restrictions separately, preserving recovery access. Keep the build usable with Play omitted throughout.
