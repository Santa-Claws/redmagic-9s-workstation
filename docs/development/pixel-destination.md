# Direct Instagram destination for Pixel Share

**Host prototype only.** The [existing sender](pixel-share.md) always opens Android’s Sharesheet. Its `ShareActivity.outgoing()` uses `Intent.createChooser()`. That wrapper also carries the copy’s read grant and can display a preview before an app is chosen. Choosing Instagram by label or icon does not authenticate the receiver. If unsure, cancel and tap **Stop sharing** back in Pixel Share.

## What the prototype adds

[Destination.java](../../scripts/privacy/pixel-destination/Destination.java) prepares an explicit, single-component Android share in memory. It never launches an app. The prototype has no real signer pin or receiver class. Both would need independent verification before use. Package name alone cannot identify the publisher on a fresh installation.

* The lookup probes only `com.instagram.android` for a default `ACTION_SEND` handler for `image/png`. The probe contains no URI or grant. A future variant would need one exact package under manifest `queries`. The existing sender only queries the system picker.
* A single current certificate must match a reviewed SHA-256 digest. A past signer alone fails. The package must be installed and enabled under a regular Owner app UID with no declared shared UID. The exact reviewed exported activity must appear once. Other activities, including edit targets, are never selected as substitutes. An alias, suspension, missing handler, mismatched UID or ambiguous result blocks the direct route.
* The outgoing intent carries just the currently active Pixel Share URI in the stream and one clip item, with read access only. There is no chooser, original picker URI, caption, write permission, edit request or request for a result.

## Check the reader when it opens the copy

The existing source checks the active token, expiry, Android URI grants and read-only mode. [The offline guard](../../scripts/privacy/pixel-destination/ProviderGuard.java.in) runs **only on a temporary copy** of the digest-checked provider. A direct publication now creates a fresh token with an immutable destination policy and the matched UID under the same lock. A normal chooser publication creates a separate token without that extra restriction. Neither token can switch modes.

For direct tokens, `openFile`, `query` and `getType` require the original UID, exact calling package and a new lookup of its current signer and app state. Missing caller information or failed lookup denies access. The lookup runs outside the token lock. A final size check rejects a token stopped or replaced during lookup. No caller is inferred from a supplied intent extra or from the proxy descriptor callback thread.

Relevant frozen Lineage code under `frameworks/base/core/java/android/`:

* `content/ContentProvider.java:588–604,1183–1207` checks Android file permission before invoking the provider and sets thread-local attribution for the call. `getCallingPackage()` can return null. When attribution exists it calls `AppOpsManager.checkPackage` with the Binder UID. This checks package membership and does not verify a signer.
* `os/Binder.java:394–402` explains when `getCallingUidOrThrow()` rejects missing identity. `app/ApplicationPackageManager.java:277–287` and `content/pm/PackageManager.java:11904–11919` show that package lookups can be cached. A repeated lookup cannot guarantee atomicity with replacement.

## Before any integration

Offer a separate, clearly labelled action after reviewing the PNG. Keep the user’s existing chooser action independent. Resolve again on the final tap. On failure, expire the copy and report the failure without falling back to another target. Use ordinary `startActivity` without requesting returned content. Keep the system picker as the only result source. Do not automatically publish or accept an edited or returned URI.

Test actual replacement, forwarding and legitimate receiving flows with disposable apps. A delegated reader under another UID will be rejected even if Instagram intended to use it. The guard applies at provider entry. It cannot prevent a recipient from forwarding an already-open descriptor, saving bytes or uploading them.

An explicit Android target does not select an Instagram account or guarantee a specific composer, an editing step or confirmation before upload. A recipient can save, reshare or re-encode the image, or ask for more permissions. Keep library and contact access denied. Verify the visible account and destination before posting. If Instagram refuses PNG, do not resend the original automatically.

## Offline reproduction

Use the [prepared Android 16 host inputs](../../scripts/android-lab/README.md) and a dedicated private scratch directory.

```sh
python3 -IB scripts/privacy/pixel-destination/test.py "$FROZEN" "$HOST_DEPS" "$SCRATCH"
```

The public SDK 36 compilation and ten Robolectric tests passed. The tests use a synthetic package manager, synthetic signing records, a temporary marker in the existing provider and Android intent parcel round trips. No APK is produced. Simulated cases include an incorrect UID, missing or blank attribution, a different package, forwarding, removal, signer or UID changes, stale tokens and returning to chooser mode. Binder identities and package lookups are shadows. The tests do not establish real Binder attribution or proxy descriptor delivery, live package visibility, signer authenticity, real URI delivery, Instagram compatibility or the behavior of Android’s chooser UI.
