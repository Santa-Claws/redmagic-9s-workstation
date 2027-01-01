# Two independent typed reads on Android 16

**Host checks and seven API 36 Owner cases passed.** The APKs are disposable test packages. Each side independently verifies the same installed, code-free holder and parses the pinned v179 bytes. Only a fixed comparison word crosses Binder on success. No Google app, account, configuration object or settings value crosses the test interface. Nothing applies the policy.

## What is compared

The [builder](../../scripts/play-merge/services-typed-trial/build.py) extends the pinned [retirement trial](play-services-retire-trial.md). It keeps peer checks, the nested Receiver, service lifecycle and status counters. Both manifests add one package visibility query for the synthetic holder. They request no new permissions. The trial launcher still requires DUMP from the launching process. The client still requests only the receiver's custom permission.

Each live connect and getConfig rechecks the caller, installed holder identity, APK bytes, signing information, archive structure and payload before returning the expected word. The client requires matching replies and performs a separate typed read on its worker before rechecking its peer. Both run the [full review](play-services-config-full.md) with the process check scoped to their respective synthetic identity. Both require all projection fields and the reference counts, including 33 flags across 21 namespaces, 2 Gservices entries, 1 default expression and 6 components.

The compact word cannot represent 109 method definitions across 37 classes, 11 self checks or the broker set. [Remainder](../../scripts/play-merge/services-typed-trial/Remainder.java.in) compares their complete local contents to a pinned SHA-256, preserving list order, sorting unordered keys and sets, and encoding lengths, nullability and raw floating-point bits. Counts alone would miss substitutions. The sole output is a fixed event name. The test never calls a stub or grants a permission.

The [model generator](../../scripts/play-merge/services-typed-trial/model.py) retains pinned declaration and construction sections of the joined GmsCompatConfig, GmsFlag and StubDef in the test package. It removes the nullable annotation, retains the data constants and omits Parcelable code, lookup helpers, reflection caches, stub execution, permission checks, provider URIs, flag application and logging. This avoids hidden API dependencies. The APK uses the restricted parser from the full review. The reference parser and its host fixtures stay off device.

The code-free fixture uses the exact 13,869-byte payload with a different package name, three ZIP members and a disposable signing certificate. The APK size, digest and certificate pins are specific to the trial. A passing trial cannot establish trust in a real installed holder or prove that real Core or Store would see the holder. A changed APK or foreign certificate can fail the whole-archive pin before inner checks. Neither negative case isolates the parser or signer check by itself.

## Offline reproduction

Use the frozen Android tree, its stock out directory, pinned 1011 AIDL input, joined framework build, session source root, 1011 companion source cache, reviewed delivery directory and offline Android host dependencies from the linked checks. PRIVATE must be an existing mode 0700 directory outside the inputs and checkout.

```sh
p=scripts/play-merge/services-typed-trial
python3 -IB "$p/model.py" "$FROZEN" "$JOINED" "$SESSION_SRC" "$COMPANION" \
    "$DELIVERY" "$OFFLINE_DEPS" "$PRIVATE"
python3 -IB "$p/build.py" "$FROZEN" "$STOCK_OUT" "$BUNDLE/1011" "$JOINED" \
    "$DELIVERY" "$PRIVATE/unsigned"
```

Four Android 16 host tests passed. The field-by-field comparison used the original 1011 parser with both 1009 and 1011 app versions, the full joined data types and the SDK trial model. Mutating a version ceiling, stub, self check or broker entry failed the relevant comparison. Two unsigned builds produced byte-identical APKs. Both passed public SDK 36 compilation, D8, TraceReferences, ZIP, DEX and binary manifest checks with 12 manifest mutation controls. The unsigned artifacts use impossible holder size and dummy certificate pins.

## Separate Android validation

For an authorized test, use a fresh output name and append `--sign-trial` to the build command. The disposable signer helper produces receiver.apk, client.apk, holder.apk, changed.apk, foreign.apk and SHA256SUMS. The three data APKs share one package name. No script installs anything.

On a clean unlocked API 36 Owner, check that `org.redmagicworkstation.typedtrial` with suffixes `.receiver`, `.client`, `.client.holder` and the receiver's READ_TRIAL permission are unused. Install the matching receiver and client, verify the installed hashes and distinct ordinary UIDs, then explicitly launch the receiver's .Prime. From Home launch the client's .Run with the action below. Leave it foreground until it finishes. Verify only the trial UID event sequences. Require both sides and a return to Home.

| Installed holder | Action | TYPED_RUN | TYPED_PEER after priming |
| --- | --- | --- | --- |
| Absent, changed.apk or foreign.apk, separately | REJECT | REJECTED, BOTH_DENIED, PASS | REJECTED twice, RETIRED, DESTROYED |
| holder.apk | TYPED | VERIFIED, LIVE_RETIRED, CACHED_DENIED, VERIFIED, NEW_LIVE_OLD_DENIED, DESTROYED_DENIED, VERIFIED, RECREATED_OK, PASS | VERIFIED twice, RETIRED, VERIFIED twice, RETIRED, DESTROYED, VERIFIED twice, RETIRED, DESTROYED |

Remove the previous test holder before switching variants and verify its replacement's hash. A denial without the two receiver-side typed rejection events is inconclusive. The independent monitor must still respond during denial. A timeout or Binder death fails the run. Finish by removing all three test packages and confirming the custom permission is gone.

## Device results

The first four runs used missing, independently signed, altered and matching data packages in that order. Both sides refused all three negative cases. Only the matching data completed the full lifecycle in the table. The client and service emitted three and six successful comparisons respectively.

A second pass kept the data package's UID constant. Two in-place replacements changed a matching package to the same-signer altered version and then restored the matching version. The two complete positive sequences bracketed a full negative sequence. This checks separate sessions after replacement. It leaves replacement during an active read untested. APK hashes matched before every test. All trial packages and their custom permission were absent after each pass. No test identity or key is a production input.
