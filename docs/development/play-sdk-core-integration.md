# Checking the Owner provider during Android startup

The disabled [server build](../../scripts/play-merge/sdk-core-integration/framework.py) now includes both the [component](play-sdk-core-admission.md) and [authority](play-sdk-core-authority.md) checks. The receipt describes the reviewed private provider only if both package manager answers match. An absent receipt must never enable compatibility. The [stock guest](play-sdk-guest-probe.md) explains why this matters before Core can run.

## Reproduce

Use the [provider build inputs](play-sdk-core-provider.md) and an empty private temporary directory. From scripts/play-merge run

```sh
TMPDIR="$SCRATCH" python3 -IB sdk-core-integration/framework.py \
  "$OWNER_LAB" "$SERVICES_SOURCE_RUN" "$JOINED" "$SESSION_SRC" "$DELIVERY"
```

The adapter checks the existing provider and receipt bodies before insertion, pins the combined validation source and rejects changes outside the planned transformations. The host admission and authority suites passed 24 and 27 tests respectively. These counts overlap.

| Android 16 server compilation | Classes | Comparison against baseline |
| --- | ---: | --- |
| Baseline | 7200 | Reference |
| Default disabled | 7205 | 7198 identical files, two with matching instruction streams, five added |
| Isolated enabled comparison | 7205 | 7198 identical files, two changed, five added |

The enabled comparison checked the order of package lookup, validation and receipt creation in compiled code. Both lookup results use the same matching routine. No change to the Android cross-user permission is part of this proposal.

This is a Java compilation and disassembly check. It cannot show which Binder identity a live call sees, invalidate a previously returned reference, or establish safety across package replacement. Neither comparison was deployed. Keep the default disabled pending those checks and a bootable isolated image.

## ARM64 runtime check

Using the [existing guest prerequisites](play-services-arm-guest.md), run the baseline and extension separately from scripts/play-merge.

```sh
python3 -IB sdk-core-provider/guest/test.py "$FROZEN" "$STOCK_OUT" "$CATALOG" "$SCRATCH"
python3 -IB sdk-core-integration/guest.py "$FROZEN" "$STOCK_OUT" "$CATALOG" "$SCRATCH"
```

Both independently pinned DEX files passed on the stock ARM64 interpreter. Each replay checked both 42-entry provider lists, ordinary singleton denial and Owner-specific metadata. The extension also ran eight admission cases on the signed Core 264032035 package metadata.

Only the consistent pair passed. Stock flags or a missing answer on either lookup, a stopped state, a different update time and an exported authority all failed. The test also checks that a failed first answer prevents the second lookup. The two replies are injected by [AdmissionTrial](../../scripts/play-merge/sdk-core-integration/AdmissionTrial.java) using generated metadata and a copy for the second answer. This checks the validator on ART. It does not exercise live package indexes, caller identity, an installed companion, or Google executable code.

The [replacement experiment](play-sdk-guest-probe.md#replacing-a-running-package) shows why even valid metadata cannot prove a successful restart.
