# Disabled SDK 36 core APK

**Host only.** This check combines the reviewed [SDK core](play-sdk-core.md) and its resources into one reproducible unsigned APK. No module is added to a product. Do not sign, install, publish or activate the result.

The package is `org.example.inertcore`. The sole declared class is `app.grapheneos.gmscompat.App`, a disabled Application with backup off. No provider, RPC authority, service, receiver, activity, instrumentation, role, permission, shared UID or package queries are declared. The original DEX still contains unregistered classes, including the provider. No application code runs during this test.

## Reproduce

Use absolute paths to the frozen checkout, matching stock output, and a retained SDK core work directory from the validated protocol build. Only these three files are consumed from `CORE`.

- `minimal/compiled.zip`
- `minimal/resources.apk`
- `closure/merged.zip`

From the repository root, choose a private directory outside the checkout and all inputs.

```sh
set -eu
scratch=$(mktemp -d "$SCRATCH/inert.XXXXXXXX")
python3 -IB scripts/play-merge/sdk-inert/build.py \
    "$FROZEN" "$STOCK_OUT" "$CORE" "$scratch/core-unsigned.apk"
```

The regular SDK core runner deletes its work directory on exit. To integrate this check in a fresh replay, invoke the command from the host harness immediately after `protocol.validate(frozen, stock, companion, work)`, passing `work` as `CORE` before temporary cleanup. Never substitute the app-only DEX or the smaller receiver trial.

## What the check proves

1. Input digests cover the three build artifacts, SDK 36 platform jar, AAPT2, zipalign, dexdump and source manifest. Two independent private work directories must produce identical bytes.
2. AAPT2 relinks the three drawables, 27 strings and pinned config asset. The resource dump must match the reviewed shell apart from the package name. The generated Java resource IDs and namespace must match the core compilation exactly.
3. The aligned APK must contain exactly seven reviewed entries, including the original 215,940-byte DEX. AAPT2 reads the binary manifest and permission report from that APK. The full manifest dump and APK are pinned. Dexdump checks 234 unique class definitions and verifies the declared Application has the expected superclass, visibility and public zero-argument constructor.
4. Twenty-five in-memory mutations of inspector output and archives must fail. They cover added components and permissions, enabled state, backup, package or class changes, constructor and superclass mismatch, extra DEX or signature files, altered payloads and trailing bytes. A separate run with one extra byte in the input merged archive also failed before export.

The verified result is 237,155 bytes, SHA-256 `a289c7ef5848b71a8fd84bf79076468e5ab823eba1c07db35025e3c65b0b284f`. This proves packaging consistency only. The synthetic package deliberately differs from the process name expected by the original companion. No runtime initialization, caller trust, Binder behavior, permission decisions, installation or updates were tested here.
