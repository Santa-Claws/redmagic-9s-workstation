# Disabled Owner integration preview

This is an offline source and build test for LineageOS 23.2 on tiro. It produces no installable ROM. It does not supply working Play services, permission scopes or a replacement for the installed Settings APK.

## Reproduce

Use the pinned [lab inputs](../../scripts/play-merge/README.md) and an empty destination in a private directory. Run as a regular user. The source and build output stay separate.

```sh
p=scripts/play-merge
python3 -IB "$p/preview.py" "$SOURCE" "$PREVIEW" \
    --inputs "$LAB/port/review" "$DONOR" "$LAB/inputs"
python3 -IB "$p/preview.py" "$SOURCE" "$PREVIEW"
python3 -IB "$p/preview-tests.py" "$SOURCE" "$PREVIEW"
```

Generation checks the input pins and each transform before writing a new tree. Verification reconstructs the inventory from disk, including the digest of every original path a changed file replaces. It requires a separate list of 87 protected Lineage files to match stock and remain outside the overlay. The reader rejects additional directories, links, special files, executable sources, whiteouts and overlay metadata. Run it on a trusted local filesystem. These checks do not defend against a concurrent writer or an attacker changing the verifier itself.

The integrated run used 363 changed or new files with inventory digest `c6b35643955bee97144701af9eed992e5e5a66d100fc84d7f205d9ea54f75d8c`. The mutation test rejected 23 invalid variants. The source includes the same Nubia and network summary transforms as the installed Settings update, plus a gated Owner controller. All five changed Settings Java files compiled together, and AAPT2 checked the new resources. This leaves the existing phone setup alone.

## Review order

1. Rebuild the [Binder generator](play-proxies.md) and inspect the [library and companion checks](play-trust.md). The [modules](play-modules.md) remain disabled with no release keys or product inclusion. No companion code is allowed to run in normal apps.
2. Compare the [dormant hooks](play-dormant.md), [installer policy](play-installer-safety.md) and [app behavior](play-ordinary.md) and [permission guard](play-permission-guard.md) with stock. Five compiled role, service and package entry points must be no-ops. The stock reset protection service, app crash reporting, trace file permissions and framework permission manifest are checked separately.
3. Check the [messaging permission](play-sender.md) and [installer session fixture](play-prompt-fixture.md). The fixture uses an empty abandoned session. An isolated [sender policy](play-send-policy.md) tests 58 messaging cases. The [package check](play-update-policy.md) documents the current version and installation blockers. No Play package was installed.
4. Treat [contact filters](play-contact-test.md), [storage behavior](play-storage.md) and [revocation](play-revoke.md) as isolated tests. The host compiler exercises provider candidates separately. The overlay does not enable these routes for real apps.
5. Review the [API delta](play-api.md). The standalone comparison still has pre-existing errors. A successful build graph alone cannot verify compiled APIs.

Before an active build, resolve current signed package versions, messaging ownership, API and hidden API compatibility, prompt handling, signing and update channels, and enforcing SELinux policy. Verify each change in an isolated test product. The release path additionally needs an upgrade, rollback, hardware, telephony and daily use test on tiro.
