# Offline SDK 36 parser trial

An ordinary Owner app can verify and inspect one reviewed configuration without accessing any installed Play app. This experiment requests no permissions. It exposes one test activity, accepts no caller-supplied policy, and never applies settings, invokes stub behavior or publishes results to a companion. The only packaged asset is the authenticated code-free holder. Keep both APKs and all build inputs outside the repository.

## Rebuild

Use the [SDK core](../../../docs/development/play-sdk-core.md) revision 7 joint tree, matching stock output, frozen source, existing private signed catalog and the [candidate](../config-candidate/) cache. The cache must contain the exact v179 base APK and separately reviewed source. From the repository root use a new file in an existing private scratch directory.

```sh
umask 077
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-holder-parser/build.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT7" "$CATALOG" "$CACHE" "$SCRATCH/parser.apk"
```

The build rechecks the historical catalog snapshot, holder identity and signature, and the exact source bytes. It never fetches updates or treats that snapshot as a current feed. It compiles against the public Android 36 SDK and runs DEX reference, manifest, payload and whole-APK digest checks. The expected unsigned SHA-256 is `82ecc0fb32051ff7e7a0c7b140c2502527dd29797ab2008b02eeae5b288af796`.

## What changed for SDK apps

* The unchanged revision 7 companion parser still rejects v179 at its embedded v170 entry point. The host exercises its strict parser separately with both snapshots and four malformed controls. As in [local-policy](../local-policy/), public method names come from the pinned host framework and overlay classes. This includes types absent from the public SDK such as HookedLocationManager.
* The trial uses [PinnedHolder](../sdk-holder/PinnedHolder.java) twice instead of that asset entry point. It keeps the real parser loop, section handling, line grammar and strict invalidation. The self version is fixed at the reviewed companion version 1009. Only field declarations and constants are retained from the three framework data types. No framework parcel or execution methods are included.
* Runtime reflection over non-SDK APIs and hidden permission fields is replaced with exact membership checks against 109 class/method pairs and 11 permission names emitted from the successful host parse. Their combined digest is pinned independently. This validates the reviewed names against the host model only. It cannot establish method signatures, phone-side API availability or permission eligibility. Parsing relies on the authenticated byte pin and is unsuitable for arbitrary input.
* The host reruns the same Probe using Android collection stand-ins. The APK uses real SDK collections. Probe checks the version ceilings, contacts condition, flags, stubs, component records and permission-related data. It requires rejection of altered method, permission, flag action, component mode, section and permission mode. No records are acted upon.

For a separate approved device check, start with the package absent. Sign the verified APK with a disposable signer, verify installation in Owner and launch `org.redmagicworkstation.holderparser/.Run` with action `org.redmagicworkstation.holderparser.RUN`. Look for `PARSER_TRIAL PASS` in that activity's dump, then repeat after a cold start. Remove only the trial package afterward. A pass still leaves the Core and Store caps at 245099999 and 84459999, respectively. No Play role or installation path is enabled.

## Android 16 result

On 2027-01-01 three private builds produced identical unsigned bytes. The RedMagic 9S Pro returned `PARSER_TRIAL PASS` on first launch and after a force-stop. Both runs verified the holder, checked the parsed records and rejected all six altered inputs. The installed SHA-256 matched the signed test APK. The test app and laptop copy were removed. The holder package stayed absent and SELinux stayed enforcing.

This checks parser behavior against a fixed inventory. An inventory match cannot prove the actual device implements the corresponding methods. The test supplies no compatibility rules to running apps.
