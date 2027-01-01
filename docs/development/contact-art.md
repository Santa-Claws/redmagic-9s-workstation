# A selected number in an Android 16 remote cursor

**Experimental, offline only.** In the [one-number selection experiment](play-contacts-provider.md), a new query failed after revocation. A reader that had already opened the result could still fetch the originally selected number for the first time after revocation. Requery returned the same number. The replacement value stayed private. Treat an open cursor as a disclosure. Keep Instagram's Contacts permission denied.

## Reproduce

Use the private [Android 16 Binder guest inputs](play-services-arm-binder.md), the original contact sources from [the host experiment](play-contacts-provider.md) and a scratch directory owned by the current unprivileged user with mode 0700.

```sh
python3 -IB scripts/privacy/contact-art/test.py "$FROZEN" "$STOCK_OUT" "$SCOPES" "$SCRATCH"
```

The [fixture](../../scripts/privacy/contact-art/) starts two Android 16 ARM64 ART processes under QEMU without networking. Kernel Binder conveys the actual calling UID. The service attaches a test provider under UID 10000. UID 10001 submits IContentProvider queries and reads the remote cursor. An in-memory Android SQLite database holds only invented rows. The test uses the same transformed query body as the host test. Its test-only control interface supplies the selection, fake package and scope state and changes to the synthetic data. No phone, manifest, real accounts, installed packages or live system services are involved.

| Check | Observed |
| --- | --- |
| 23 row states, including an ID above 32 bits | Four matched and 19 returned empty. Reusing each consumed request failed. |
| Identical row recreation | Matched. Equality of all tested fields cannot prove the record was never deleted. |
| Unarmed, expired, shared UID, disabled, mismatched or changed scope during query | Six denied. |
| Different data ID, extra column or SQL filter | Three denied. |
| Open result with no initial window, revoke and replace data | A fresh query was denied. Both the first remote window and requery returned the earlier selection. |

The cursor contains the fixed selection after a database match. Android's CursorToBulkCursorAdaptor can fill a window later. It does not rerun the scope checks in the provider's query method. Revocation cannot recall text or a window already delivered to a recipient. Any additional checks before delivery must also handle the lack of an active ContentProvider calling-package context on later cursor requests.

The fixture replaces ContactsProvider2 startup, package and AppOps lookup, selection issuance and account management. It cannot establish Android-wide permission enforcement, process recovery, concurrency or daily use. For ordinary sharing, prefer [selecting one field as text](contact-value.md).

## Delaying the first value

An optional second build changes only the synthetic provider and test client. Run the same command with the extra flag.

```sh
python3 -IB scripts/privacy/contact-art/test.py --deferred "$FROZEN" "$STOCK_OUT" "$SCOPES" "$SCRATCH"
```

The [delayed cursor](../../scripts/privacy/contact-art/Deferred.java.in) keeps a null placeholder in the local row. The caller can see the column name and row count immediately. The service releases the value at most once, checking the caller and selection before and after filling the remote window. A later cursor request has a Binder UID but lacks the original query attribution. The fixture checks the original package against the UID and rejects a shared UID. It refuses requery and drops its pending reference on close or the first fill attempt.

Four consecutive runs of the final fixture passed the original row and query cases. After revocation a new query and both attempts at the first window failed. Seven further checks rejected revocation just before or during the copy, a changed selection, a simulated revoke and regrant, expiry, a new shared UID and a changed package UID. After successful delivery, the original window remained readable even after revocation.

The renewal check depends on a test-only ordered invalidation signal. There is no real issuer or durable generation binding yet. The last check and delivery are separate, and a process can always keep a copy. This does not solve concurrent revocation, exact recreation of an identical row, delegation of a window already received or hiding the match count. Nothing here enables an Android permission or installs a provider.
