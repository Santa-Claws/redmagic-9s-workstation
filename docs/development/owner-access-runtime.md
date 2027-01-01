# Instagram file access confirmation on Android 16

**Offline host tests only.** This checks the [Owner confirmation](owner-access.md) before installing a Settings update. It uses synthetic provider records. No phone, Instagram installation, personal files, root, live grants or network access are required.

## Result and fix

Two of the initial seven tests reproduced a stale confirmation in the Android 16 host. Pressing the positive button and canceling before its callback ran still issued a clear. Pressing Cancel followed immediately by the old positive button also issued a clear. The original template SHA-256 was `9162fbc0e2f724fa7106c5d4c37c085789b439decac50df81e003f1dcdc5076f`.

The AndroidX AppCompat source posts button and dismissal messages separately. The old handler relied on the dismissal listener to invalidate the dialog. The [updated handler](../../scripts/privacy/owner-access/OwnerAccess.java.in) invalidates on the negative callback and accepts the positive callback only from the current, still-visible dialog. Pause still invalidates synchronously. The positive button requests Android’s obscured-touch filter. A completed positive action cannot be undone by a later cancellation.

## Reproduction

Use existing pinned [Android host dependencies](../../scripts/android-lab/) and the frozen Android tree. Set `WORK` to an empty, private, mode 0700 directory outside the checkout and the source tree. Set `HOST_INPUT` to the private archive cache. From the repository root run

```sh
TMPDIR="$WORK" python3 -IB scripts/privacy/owner-access/test.py "$FROZEN"
python3 -IB scripts/privacy/owner-access-runtime/test.py "$FROZEN" "$HOST_INPUT" "$WORK"
```

The first command compiles the actual AppCompat method calls and checks state transitions with synthetic inputs. The second uses the shared offline Android 16 runner, stages from the current overlay generator and extracts the unchanged click handler, dialog methods, pause, clear, refresh and row removal methods. It verifies the pinned AppCompat source and its button dispatch ordering.

The runtime harness uses an Android platform Fragment and AlertDialog with Robolectric’s paused main looper, synthetic package metadata, stand-ins for Settings preference rows and framework string IDs. Android ActivityManager and UriGrantsManager route calls to a test-only IUriGrantsManager replacement. Assertions check the exact package and user, number of clears and refreshes, removal of the old provider row, button visibility and preservation of a second package and another user in the fake service. The fake service models saved and temporary grants separately. It cannot prove the behavior of a real system server.

## Coverage and remaining checks

All 12 Android host cases passed after the fix. They cover both queue races, double confirmation, Cancel and reopen, stale input after dismissal and reopen, pause, activity recreation, orientation change with the recreated window made visible, a new user restriction, package update, temporary-only grants and the stock one-tap path for an unrelated app.

The installed AppCompat window, AndroidX fragment lifecycle, real touch input and physical rotation remain untested. On a disposable target, inspect layout and cancellation with synthetic files before any real clear. The existing package-name clear is still a bulk action with a gap between checking the package and sending the request. The confirmation adds no per-file scope enforcement.
