# One Owner, sandboxed Play and app permissions on tiro

The [Owner pilot checkpoints](play-owner-blockers.md) separate cold startup, account sign-in and ordinary installation prompts. The private reader passed [nine disposable cold launches](play-services-foreground-trial.md) in Owner. The [disabled framework and services build](play-services-platform.md) remains a host experiment. Google Play remains unavailable in this build.

[Android 16 metadata checks](play-sdk-bound-state.md) distinguish a fresh Play services install from a retained shared identity. [Upstream startup and update tests](../../scripts/play-merge/sdk-release-policy/) show why the project keeps a separate release gate. The [Core flag replay](play-sdk-core-flags.md) stops before broadcasting. Google Play remains unavailable for daily use.

The [server-side observer](play-sdk-bound-server.md) now checks an independent process and package snapshot in the test build. The [newer Play services generation](play-process-generation.md) needs coordinated changes to process selection and communication with the system companion. Upgrading just the companion would break the Android 16 reference path.

For Instagram, [one-picture sharing](pixel-share.md) passed a synthetic device test with separate app UIDs and explicit revocation. Instagram itself and the full chooser path remain untested. The [saved file access review](instagram-review.md) covers grants that are separate from photo permissions.

[The Android 16 startup test](play-sdk-startup-device.md) rejected a different caller and untrusted configuration replacements over a live Binder connection. The [catalog checkpoint](play-catalog-checkpoint.md) remembers verified release metadata between reviews. Neither test enables the Store.

The [Owner authenticator preflight](play-sdk-account-check.md) can check the historical Core package, authenticator metadata and service declaration without accessing accounts. A match cannot authorize sign-in.

The [combined framework checks](play-sdk-joint.md) caught and corrected lost Settings methods and renumbered Binder calls. The [installed configuration reader](play-sdk-delivery.md) and [installer revocation tests](play-installer-isolation.md) remain independent trials. Play activation, installation and account sign-in are still blocked.

The [smaller companion](play-sdk-core.md) passes Android 16 host linkage checks with 79 Kotlin dependencies. Restricted reflection in the [full UI build](play-sdk-app.md), config delivery and the Store install path still block daily use. Keep Google Play disabled.

**Decision for LineageOS 23.2 / Android 16** — Run daily apps, official Google Play, Termux, Arch and Hyprland in Owner. Keep a single launcher, notification stream and account session. Instagram is the only app targeted for extra restrictions. No secondary user, work profile or Private Space setup. Play compatibility remains a source experiment. [Fresh-socket tests](app-routing.md) exercised per-app routing on the phone. [Existing TCP connections](app-routing-session.md) still need a live trial.

Android gives apps separate UIDs and private data by default. In Owner, apps can cooperate through Play APIs, exported components, shared content and user grants. Play can observe requests made to it. Restricting one UID does not constrain every service it can contact. Root and an unlocked bootloader further limit comparisons with a supported GrapheneOS phone.

Android 16 [provider trials](play-sdk-provider.md) verified synthetic Binder transport and rejected malformed calls. The [restricted protocol tests](play-sdk-core.md) denied a forwarded handle to both an ordinary app and an isolated process. The [offline parser](../../scripts/play-merge/sdk-holder-parser/) accepted authenticated config 179 and rejected six malformed controls on the phone. The [component trial](../../scripts/play-merge/sdk-components/) applied and restored a six-rule projection to inert services in its own package across five fresh processes. All test packages were removed. The companion remains inactive.

## Everyday defaults

* Keep SELinux enforcing. Audit the actual Magisk grants before testing. Allowlist only reviewed, necessary launchers with verified package identity and signer. Revoke stale grants after review. No automatic approvals, standing Shell grant, generic root command endpoint or root for Play, Instagram, Termux or VPN clients. Limit the existing Arch launcher to fixed operations and drop privileges before accepting input.
* Check exported intents, URI grants, mapper accessibility events, localhost, abstract sockets, clipboard and file sharing with Linux running and stopped. Require authenticated or private IPC for bridges. Keep broad Android storage mounts and root sockets away from guests. Test with synthetic files and contacts.
* Leave normal apps on existing defaults. Follow the [network plan](app-routing.md) for optional routing. Keep phone, IMS and messaging settings unchanged.

## Instagram first

The [App info shortcuts](owner-settings.md) for contact and visual media grants passed host checks in a combined Settings APK. Device testing with [code-free fixtures](owner-trial.md) remains pending. These rows do not implement provider-level scopes.

| Area | Initial policy | Usability test |
|---|---|---|
| Contacts | Deny contacts and leave in-app contact uploading off | Login, search and DMs without address book access |
| Photos and files | Use Android Photo Picker, selected media or an explicit share. Deny broad library and all-files access | Post one selected image and a video. Confirm an unselected marker stays unavailable |
| Camera and microphone | Deny until needed, then use one-time or while-in-use where offered | Capture a story and record a voice message. Check revocation |
| Location and devices | Deny location, nearby devices, phone, SMS and special access | Feed and posting without grants. IP-based location remains possible |
| Notifications and background | Keep notifications available for DMs. Avoid blanket battery or background blocks | Receive a message after sleep and confirm uploads finish |
| Network | Start with normal connectivity outside the tailnet. Offer verified VPN-only mode separately | Verify DNS, internet egress and LAN exposure before making isolation claims |

The [explicit sharing trial](share-trial.md) passed two fresh installations on the device. An ordinary app could read just one deliberately shared synthetic item, then lost access on revocation. Instagram and the picker still need their own tests.

Previously uploaded contacts or copied files can persist after revocation. Do not delete account data as part of configuration.

## Permissions audit and port criteria

The frozen [Lineage PermissionController](https://github.com/LineageOS/android_packages_modules_Permission/tree/ee30155a8872cd022b5b7fb1983fdcf09e752723/PermissionController/src) contains selected-media grant handling. The inspected controller and local Settings sources showed no Graphene scope controls. Verify installed behavior with a test app before adding code. Use permission management, one-time grants, approximate location, auto-reset and the privacy dashboard where available. Check app-specific special access separately.

* **Storage Scopes** — Start with [selected media](https://developer.android.com/about/versions/14/changes/partial-photo-video-access), the system photo and document pickers and share intents. If an app insists on broad access, evaluate the Graphene framework, PermissionController, MediaProvider and filesystem filtering together. Test app-created files, selected directories, denied siblings, metadata, saved URI grants, reboot and revocation.
* **Contact Scopes** — Start with denial. Where supported, [contact picking](https://developer.android.com/guide/components/intents-common#Contacts) grants narrow access to a selection. For apps requiring a full permission, evaluate ContactsProvider, permission UI and framework changes for an empty or selected view. Test lookup by number, groups, photos, writes and sync with dummy records.
* [Graphene scopes](https://grapheneos.org/features/#storage-scopes) can present a compatible permission view while restricting data. Never simulate success without enforcing the underlying data limits. Keep both ports independent of Play and defer them if the ordinary controls meet the use case.

## Why this needs ROM work

[GrapheneOS's guide](https://grapheneos.org/usage#sandboxed-google-play) describes ordinary, unprivileged Google packages plus OS compatibility code. A profile by itself cannot provide that code. Standard privileged GApps, a root module installing system Google packages, and microG each miss part of this requirement. Installing a helper APK alone is insufficient. The [older Lineage port](https://github.com/fireclaw722/Lineage-GMSCompat) targets Lineage 21 and is useful for its dependency history only. No verified ready-to-flash tiro 23.2 port was identified.

## Implementation order

1. **Record the Owner baseline.** Run the probe below. Verify the permission and bridge checks above before installing Play. Keep the daily phone untouched during source experiments.
2. **Build an isolated source experiment.** Freeze the actual signed build manifest, device patches and toolchain. Compare its framework revision with this [Android 16 QPR2 upstream manifest](https://github.com/GrapheneOS/platform_manifest/blob/337c309956cf5338589b96275ef38d16425c3cd1/default.xml). This historical snapshot identifies projects, not a current security baseline. Pin compatible immutable commits and review subsequent security fixes before deployment. Track paths, licenses, dependencies and local diffs. Avoid importing Pixel hardware, bootloader or vendor changes.
3. **Port the compatibility layer behind a build option.** Trace framework startup and package identity checks, package visibility, permissions, Binder exception handling, installer sessions, background jobs, notifications and location routing in frameworks/base. Audit dependencies in PermissionController, PackageInstaller, Settings, product configuration and SELinux. Bring up [GmsCompat](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat), AppCompatConfig and the matching external configuration artifacts. Separate trusted OS helpers from Google UIDs. Require the correct package and signing identity for every specialized path, enforce the calling user, and test a mismatched signer. No blanket permission grants, signature spoofing, privileged Google packages or SELinux relaxation.
4. **Solve distribution before login.** Audit the upstream App Store client, repository eligibility, config signing keys and update chain on a downstream ROM. Do not assume GrapheneOS infrastructure will serve this build. Require a reproducible, authorized source for complete Google-signed split packages and validated signer lineage. Keep proprietary binaries out of Git. For a fresh install target Play services and Store together. The upstream guide describes Google Services Framework as a legacy dependency. Track [GmsCompatConfig updates](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/releases) independently of full OTAs. Block rollout if configuration and Google app updates cannot be maintained.
5. **Test away from the daily phone.** Build a disposable ARM64 virtual Android target first. Use a test account only after isolation checks. Verify Store login, install and update a free app, rejection of unauthorized installs, app uninstall, notification delivery, permission denial, reboot and account removal. Verify missing permissions fail safely. Exercise a Play update and a config update. Virtual results cannot prove hardware integrity, telephony or DRM.
6. **Stage a separately approved device trial.** Review the signed OTA diff, security levels, recovery and exact matching boot images. Preserve signing continuity, verified backups and a tested recovery route. A previous build may reject newer app data or rollback indices. Never assume a downgrade works. No flashing, wipe, slot or boot-security changes are part of this plan. Retest calls, SMS, data, IMS, battery, triggers, slider, audio and Linux coexistence for 72 hours. Record Play Integrity, payments, banking and DRM individually. Store login alone proves none of them.

## Read-only Owner probe

Select the phone via ANDROID_SERIAL, then run from the repository root.

```sh
adb shell -T sh -s < scripts/diagnostics/play-boundary.sh
```

The baseline showed SELinux enforcing and no Play services, Store or Google Services Framework in Owner. After the port require Store and services in Owner with neither SYSTEM nor PRIVILEGED flags. Check the active package, original factory status, signer lineage, runtime grants, app-ops, roles, allowlists and SELinux domains independently. This probe alone cannot establish isolation. Verify user consent for installs, denial of silent privileged operations, notification delivery and a clean uninstall path. Keep Play optional at every build.

## Implementation

The [disabled integration preview](play-preview.md) compiles on the host. It does not provide a working Store on the phone.

See the [upstream baseline](gmscompat-port.md), [merged framework and package manager tests](../../scripts/play-merge/README.md), [Instagram review](../../scripts/privacy/README.md) and [tested Settings navigation](app-routing.md#settings-validation-on-tiro). The companion and scopes remain host prototypes. A test-only [Binder fixture](../../scripts/play-merge/fixture/README.md) passed on API 36. No Google package, scope enforcement or new privileged service has been deployed.

### Single Owner decisions after testing

* **Contact sharing.** Keep broad Contacts access off for Instagram. Where an app supports the [stock picker](owner-contact-picker.md), selection can expose additional information from the selected data row. Manual entry gives better control. The [provider experiment](play-contacts-provider.md) checks a selected number against a specific record. A row ID by itself cannot authorize future reads. No selection issuer or live filter is installed.
* **Google Play.** Both the [signed Store split set](play-installer-identity.md) and a [newer publisher-signed base](play-installer-options.md) lack the ordinary install request declaration. Stock Lineage cannot offer a normal install confirmation from that package. Play activation stays blocked. Require verified committed package identity, Owner-only opt-in, an Android-controlled prompt and independent checks of every session before considering an installer. Preserve existing PackageInstaller and system security decisions.

The [restricted Android build](play-restricted.md) passed the 35 host API comparisons. A [second profile](play-standalone.md) removed the client loader and also matched all 35. Both profiles stay disabled pending runtime, install and update checks.

The [offline policy comparison](play-local-policy.md) identifies the compatibility rules that could mask denied operations. All remain disabled.

The [optional Tailscale shortcut](tailscale-settings.md) opens the client’s settings from App info. It leaves app membership and Android network rules unchanged.

On Android 16 the [integrated protocol trial](play-sdk-integration.md) verified a signed config and changed six inert client services, then restored them. In the [first-launch replay](play-gsf-first.md), Android ignores the shared UID on a clean Core install. Existing users can have different state. The [installer lifecycle replay](play-request-lifecycle.md) found that withdrawing the request alone can leave the prior installer storage decision in effect. All three results feed a disabled preview.
