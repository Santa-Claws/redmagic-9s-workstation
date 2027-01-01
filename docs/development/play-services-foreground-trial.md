# Cold launches on the RedMagic

**Nine disposable client launches passed on Android 16 in Owner.** This checks the [foreground observer](play-services-first-resume.md) in an ordinary application process with a real four-APK installation, lifecycle callbacks, Binder, and an independently signed data-only package. Only the test application calls the observer. The installed framework and its startup path remain unchanged.

## What ran

The [fixture builder](../../scripts/play-merge/services-foreground-trial/build.py) reuses the pinned [split client and service](play-services-read-trial.md) and [typed configuration checks](play-services-typed-trial.md). It changes the synthetic client's application class and checks the remainder of its compiled manifest against the prior digest. Its launcher continues to require the caller to hold Android's DUMP permission. The trial has no Internet permission or root grant. A process restart is required for each case.

[Launch.onCreate](../../scripts/play-merge/services-foreground-trial/Launch.java.in) registers a single observer and tries to register it a second time when the test activity starts. The trial requires one registration, no package receiver and no binding before the first resume. Only the synthetic package qualifies. The app checks foreground state at receiver registration and binding. The real peer checks run on a worker. A match requires three successful identity observations and agreement with the typed v179 model before the shared five-second deadline. Completion requires balanced lifecycle, receiver and binding counts on the main thread.

The client reads the full typed subset. The receiver independently checks the installed package and returns a compact reference value. The payload comes from the reviewed configuration. The holder APK uses a throwaway test signer. It is neither an upstream signed package nor permission to deploy that configuration.

## Device results

Each run began from Home, with the complete split set verified, a primed receiver and a fresh client process. Only the fixed result tags from the two fixture UIDs were evaluated.

| Installed holder and event | Observations | Client outcome | Receiver activity |
| --- | ---: | --- | --- |
| Missing | 0 | Rejected | None |
| Foreign signer | 0 | Rejected | None |
| Modified payload signed with test key | 0 | Rejected | None |
| Correct holder | 3 | Matched | Both reads, unbind |
| Activity finishes during connect | 2 | Cancelled | Unbind before delayed response |
| Service takes 6.3 seconds | 2 | Timed out | Unbind before delayed response |
| Updated to modified holder | 0 | Rejected | None |
| Correct holder restored | 3 | Matched | Both reads, unbind |
| Holder removed | 0 | Rejected | None |

The delayed remote calls completed their first check after unbinding. Neither client made a second request or accepted a result. The test packages, their custom permission and laptop staging files were removed and absence checked.

## Build for an isolated test device

Use the same frozen SDK, stock output, 1011 contract, joined source stage and pinned delivery inputs as the previous two checks. Use an unused output path in a private directory outside the checkout. The script only prepares trial APKs and their checksums. It cannot install them.

```sh
python3 -IB scripts/play-merge/services-foreground-trial/build.py \
    "$FROZEN" "$STOCK_OUT" "$DONOR" "$JOINED" "$DELIVERY" "$OUTPUT" --sign-trial
```

The app uses the same package names as the split client test. Avoid replacing an existing installation. Use an empty device for independent replay. The offline [initial flag dispatch test](play-services-initial-state.md) has a separate scope. No production Play process, account, package installer, runtime flag publication or framework hook was exercised on the phone.
