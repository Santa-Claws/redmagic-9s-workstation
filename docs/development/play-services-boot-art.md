# Offline ART checks for the disabled Android 16 framework

The separate [ARM64 guest](play-services-arm-guest.md) runs the Android 16 interpreter, framework Parcel JNI and a synthetic launch check using a temporary boot class path. The checks below cover the offline image build.

Run after the [hidden-API rewrite](play-services-boot-hidden.md) using the same account, read-only source snapshot and local build outputs. The second argument is the private directory containing the encoded candidate framework JAR.

```sh
python3 -IBu scripts/play-merge/services-boot-art/test.py "$OWNER_LAB" "$SERVICES_BOOT_HIDDEN_RUN"
```

The script requires 6 GiB of free disk and 8 GiB of available memory before each pass. It runs stock first and the candidate second, with a 7 GiB virtual address limit per child. It retains about 126 MiB under the new private `companion-lab/services-boot-art/passed.*/out` directory for subsequent offline checks. The separate diagnostic images and tool logs expire with each pass.

## What runs

* Check hashes for both recorded ARM64 commands, the host profman and dex2oatd64 tools, the 48 boot JARs, the stock artifacts, input profiles and image configuration. Stage copies in private storage. Only `framework.jar` changes in the candidate boot class path.
* Recreate the platform profile from three ordered source lists against the 16 primary JARs. Keep ART's separate profile. Run both recorded dex2oat argument vectors with their original ISA, SDK assumption, locations and hard verifier failure checks. The primary uses speed-profile. The 32-JAR mainline extension uses verify against that primary.
* Require byte-for-byte stock profile and image reproduction. Check both runs against their own pinned aggregates for all 64 primary and four extension artifacts, including symbol copies. Compare profman, image writer and debug location diagnostics, excluding profman elapsed time. Some profile entries and image field hints already fail to match stock. General runtime logging and allocator messages are outside this comparison.
* Read the class status tables from OAT version 265 using the pinned ART layout and each DEX's class definition order. Match each of the 53 DEX records by location, magic, ZIP CRC and DEX signature. The negative control pairs candidate OAT with the stock framework and must reject the mismatch.
* For diagnosis, repeat verification with all 48 JARs together as primary inputs, without profiles, using the verify compiler filter and the original access checks. These temporary images answer whether an added class still requires access checks with the full boot class path visible during compilation. The shipping graph uses the split layout.

## Measurements

All 62,840 original classes retained their exact stock status in both comparisons. The stock split had 29 entries at status 0, 61 at 7 and 312 at 10. Two stock classes remained at 10 in the joint diagnostic. The 142 added classes distributed as follows.

| ART class status | Split build | Joint diagnostic |
| --- | ---: | ---: |
| Verified with access checks retained (10) | 4 | 0 |
| Superclass validated (12) | 53 | 9 |
| Visibly initialized (15) | 85 | 133 |

The four split cases are consistent with primary compilation lacking later mainline classes. An additional verbose verifier run identified the methods below. The joint test checks the status change independently of log wording.

| Added class | Method | Relevant later dependency |
| --- | --- | --- |
| StorageScopesAppHooks | maybeModifyActivityIntent | MediaStore |
| GmcPrivSettingsHooks | setProperties | DeviceConfig.Properties |
| GmsCompatApp | maybeShowGmsCoreRestrictedBackgroundDataNotif | ConnectivityManager |
| GmcActivityUtils | handleNearbyShareActivityResume | BluetoothManager and BluetoothAdapter |

ART describes status 10 in `art/runtime/class_status.h`. It retains interpreter access checks for soft verification failures, including unresolved classes. The diagnostic changes the image layout and compiler filter together, so it cannot independently attribute each instruction to a specific missing type.

This checks host-generated ARM64 artifacts. No target code was booted. These statuses cannot prove permission enforcement, successful framework initialization on hardware, system server compatibility, package installation, sandbox behavior or application functionality. Keep the candidate disabled and the artifacts private.
