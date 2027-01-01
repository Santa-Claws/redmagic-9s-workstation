# Disabled Android 16 platform source layer

[The host checker](../../scripts/play-merge/services-platform/test.py) prepares a sparse source tree for a future isolated Lineage build. Use the [privacy-reviewed source output](play-services-privacy.md), the matching read-only frozen snapshot and the original Lineage build intermediates. No checkout, Android output directory or device is modified. The compatibility gate stays disabled.

```sh
python3 -IBu scripts/play-merge/services-platform/test.py "$OWNER_LAB" "$SERVICES_PRIVACY_RUN"
# Set SERVICES_PLATFORM_RUN to the private directory printed by the first command.
python3 -IBu scripts/play-merge/services-platform/test.py --verify "$OWNER_LAB" "$SERVICES_PLATFORM_RUN"
```

A successful run retains about 13 MiB under `companion-lab/services-platform/passed.*`. Keep the whole directory private. Only `tree/` is the overlay root. It has 156 Java and AIDL files plus `frameworks/base/services/art-profile`. The two adjacent JSON files contain the source inventory and ordered filegroup matches. Verification checks both digests, all source hashes and membership, the matching stock preimages and the absence of all new paths on stock. It does not rerun generation.

The [two ART hint edits](play-services-server-art.md) preserve inline caches and change just the method name on line 2389 and the parameter list on line 2717. The combined profile must match the reviewed ART input. The stock `art-profile-extra` suffix is excluded from the overlay because the existing rule in `frameworks/base/services/Android.bp` appends it. A disposable round trip restores 76 originals and removes 81 additions. It rejects a missing, changed or symlinked file and an extra Android.bp.

## Source discovery

The frozen Go compiler builds a small offline probe with the actual Blueprint `pathtools` sources. It passes the stock source names and then their union with the overlay to `MockFs`. All eight stock filegroup patterns, exclusions and ordered match lists must agree with captured Soong data. Three overlapping package-manager groups are tracked separately. They do not count as additional inputs to the main compiler routes.

| Main route | Stock files | Candidate files |
| --- | ---: | ---: |
| Framework Java | 4,344 | 4,398 |
| Framework AIDL | 1,529 | 1,535 |
| Services direct Java | 1,962 | 1,982 |
| Activity manager via ProtoLog | 146 | 147 |
| Window manager via ProtoLog | 268 | 268 |

Each of the 156 sources lands on exactly one main route. Reusing the old direct service exclusions would include the additional activity manager source twice. The probe derives them from the current AM and WM matches as specified in `services/core/Android.bp` lines 10–27. The [earlier source checks](play-services-source.md) also rerun the real ProtoLog transformation on 415 files and compare the stock javac, Turbine and three AIDL rule sets.

The [AIDL replay](../../scripts/play-merge/services-platform/aidl.py) uses the pinned implementation flags and actual 50-file shard size. Stock has 2,319 definitions across 47 shards. All 1,300 generated Java files matched the stock archives byte for byte. Substituting the complete discovered core group in place produces 2,325 definitions and 1,303 Java files. Only six Java bodies changed or appeared. For this comparison the checker normalizes only the output shard number in the generated command comment. All other generated text must match, including outputs from unedited importers.

The original `framework-minus-apex-defaults` already lists the entire core group in its permission annotation exceptions at `frameworks/base/Android.bp` lines 286–291. The eleven strict inputs retain both warning flags. No exception is added. Successful generation says nothing about runtime caller authorization.

## Remaining build work

The checker pins module definitions, their existing visibility, boot and service jar membership, the boot package allowlist and the stock hidden-API CSV. It adds no module, permission, donor build file, policy exception, APK, generated Java or prebuilt JAR. For a clean build regenerate hidden-API flags and metadata from the new classes. Keep the [hidden-API comparison](play-services-boot-hidden.md) as a separate control. Copying old flags into a new build would leave new members unaccounted for.

The probe uses real glob logic and reviewed source lists. It does not evaluate every Blueprint module, regenerate the Soong graph or prove downstream build success. A future isolated run should layer only the verified `tree/` over the matching snapshot, start with an empty output directory, and compare the new glob lists and generated inputs before building both platform jars. Discarding that isolated view restores stock. No install, boot, Play functionality or device privacy guarantee follows from this host check.
