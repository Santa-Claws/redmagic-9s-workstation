# Disabled Play companion modules

This preview prepares source files in memory for an isolated test tree. Both Android apps are disabled. The certificate modules are intentionally unresolved. Keep this overlay out of normal product checkouts, where even an unused dependency may interrupt Soong graph generation. There are no product changes, key operations, packaged Google apps or device writes.

## Run the host check

Use the pinned [merge inputs](../../scripts/play-merge/README.md). PRIVATE_SCRATCH must be a private directory outside the three inputs. The command prints the digest and removes its temporary copies.

```sh
python3 -I scripts/play-merge/modules.py "$FROZEN" "$STAGE/review" "$DONOR_STAGE" "$PRIVATE_SCRATCH"
```

For in-memory staging, call `modules.generate(frozen, review, donor, scratch)` with those same paths, then `modules.validate(files)` on its entire result before combining overlays. The map contains 123 new files under `packages/apps/GmsCompat` and three replacements for the reviewed AppSearch Android.bp files in framework, flags and safeparcel-processor. Reject other collisions. The AppSearch changes limit the added visibility to those two exact app packages. The digest covers sorted relative paths and file contents including the generated RPC guards.

The host run reproduced 126 files twice with digest `bd1ac0a1509a57301e4741c28dd25c3a7929f22656d94cd124465f3fe303b063`. Negative checks rejected module enablement, signer alias reuse, privilege escalation, altered companion and library permission requests, config corruption, a missing role implementation and an added sysconfig file. The generator also parses the five Blueprint files through the pinned frozen bpfmt and checks direct dependency declarations. Only the two reviewed AppSearch inputs for flags and processor and the new SafeParcel filegroup acquire companion visibility.

## Runtime assumptions to verify separately

* The trimmed companion embeds config 170 in its own assets. This supersedes the donor's standalone GmsCompatConfig dependency described in [the initial wiring audit](play-wiring.md). The parser verifies the digest at runtime. Configuration changes require a reviewed rebuild. No donor config updater, fixed notification grant, power exemption or installer is included.
* Both apps use platform APIs with minimum and target SDK 36, separate signing aliases and separate UIDs. The library requests no permissions. The companion requests foreground service and special-use foreground service, notifications, package visibility and its own signature permission. Review package visibility and the exported RPC provider before device use. Verify effective permissions after dependency manifest merging, including the companion-defined Google permissions, signer restrictions on SEND and the Settings activity's SHOW_UI gate. Test consent, foreground service starts and Doze without default grants.
* Retain the AIDL include roots, SafeParcel annotation processor and distinct JarJar relocations. The companion uses Kotlin serialization, AndroidX navigation, preferences and SettingsLib. The factory library is loaded reflectively and retains the donor's disabled optimization. The [host compilation checks](../../scripts/play-merge/compile.sh) exercise selected artifacts separately. Full Soong visibility, SDK compatibility, merged resources, DEX with transitive libraries, shrinker behaviour, API and hidden API checks, SELinux and boot remain unverified.
* Before any test product includes these modules, review and provide two independent non-platform certificate modules outside this fixture. Verify actual signer identities are distinct from each other and existing ROM keys, including after target-files signing. Check both package identities before use, especially the library loaded with code inclusion. The current factory/system and update-state checks alone do not pin the signer. Test missing, updated, disabled and wrong-signer packages. Reject unexpected code loading without weakening ART or SELinux.
