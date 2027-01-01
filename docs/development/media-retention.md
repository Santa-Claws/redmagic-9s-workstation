# What Instagram can keep after a photo share

**Android 16 host replay only.** An app can keep a photo picker read after broad library access is denied. The tests use a fictional app. They do not establish what Instagram has requested, kept or copied on this phone.

## Review in Owner

1. Open **Instagram → App info → Permissions → Photos and videos**. Prefer the system picker with library access denied. If the app requires its own gallery, try [selected photos and videos](play-storage.md). Changing that selection leaves separately saved picker grants in place.
2. Open **Storage & cache** and [review the provider counts](instagram-review.md). A missing **Clear access** button can coexist with a working temporary read. **Force stop** can interrupt an upload and leaves saved reads in place.
3. To revoke **all incoming URI grants** for this app in Owner, finish uploads and save drafts first. Use **Clear access** only if losing unrelated file or folder grants too is acceptable. The reviewed stock control acts immediately. The [candidate confirmation](owner-access.md) changes the prompt. Leave **Clear storage** and **Clear cache** alone.
4. Reopen the page and check the counts and photo permission separately. Share individual items again only when needed. Clearing grants cannot recall saved copies or uploads. Never assume it closes an existing read.

## What the replay checks

| Action | Observed with synthetic inputs |
| --- | --- |
| Pick just one of two markers | The chosen marker opens read-only. The other is denied. No persisted row appears until the receiver takes the offered read. Removing its last activity owner ends an unsaved read. |
| Release a saved read while the activity owns it | The list empties and the button disappears. The receiver can still open the item and take the offered read again until owner cleanup. |
| Leave selected-library mode | The MediaProvider callback requests deletion of selected rows. The kept picker read still opens. Conversely, clearing URI grants leaves the simulated selected row intact. |
| Clear with a file open | New opens and another take fail. Temporary shares including a Downloads grant are removed. A second app keeps its grant. The existing host descriptor still reads the next byte. A later explicit share works. |
| Recreate the grant store from persisted modes | Only the saved item opens. Clear blocks a fresh open. No disk serialization or reboot is simulated. |
| Run Force stop’s URI cleanup | The temporary picker grant ends. The saved one and an ownerless Downloads grant survive. Clear removes both. |

## Reproduce offline

Set FROZEN to the reviewed LineageOS 23.2 source root. From the repository root run with Python 3.9+ and JDK 21, 25 or 27.

~~~sh
(
    set -eu
    scratch=$(mktemp -d)
    trap 'rmdir "$scratch"' EXIT
    python3 -IB scripts/privacy/media-retention/test.py "$FROZEN" "$scratch"
)
~~~

All three JDKs passed **6 cases and 96 checks**. The [runner](../../scripts/privacy/media-retention/test.py) checks 15 source hashes before assembling temporary Java. It executes the Java picker result builder, URI manager, permission and owner transitions, picker open checks, selected-mode callback and Settings list and clear methods. It replays the grant cleanup call from ActivityManagerService. The Kotlin picker flags and activity lifecycle call sites are checked as source.

[Host adapters](../../scripts/privacy/media-retention/Replay.java.in) supply synthetic identities, exact local URIs, permission bits, selection state, UI and two tiny files. [Cases](../../scripts/privacy/media-retention/Cases.java.in) exercise the grant store in memory. Binder, AppOps delivery, SQLite, process death and Android FUSE reads remain untested. The open descriptor result is specific to the host. Use the [disposable marker trial](media-trial.md) for separate Android picker checks. It does not test persistence.
