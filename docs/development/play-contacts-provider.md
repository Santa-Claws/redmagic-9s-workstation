# One-number Contact Scopes query experiment

**Disabled.** See the [ARM64 remote cursor test](contact-art.md) for the delayed read after revocation. Keep Instagram's Contacts permission denied. Use the ordinary contact picker when the app supports it. No authority, permission, caller grant, package or device setting is installed here.

The [previous selection tests](play-contact-test.md) showed why the existing version 0 integer IDs cannot safely identify a phone number after a replacement. A new row can have the same ID, contact, MIME type and even version as the old row. This experiment tests one alternative for explicit, one-time sharing. It requires the exact value selected by the user at grant time. It cannot turn an existing number ID into such a grant.

## Run and result

Use the read-only Lineage source and the source directory from `scripts/play-merge/scopes.sh`. No Android build outputs are used.

```sh
python3 -IB scripts/play-merge/contacts-provider/test.py FROZEN SCOPES
```

The host run passed 5 ordinary DATA_ID controls, 55 scoped cases and 7 input drift checks. The harness compiles Java 17 method bodies in a temporary directory and executes the SQL in memory with synthetic records. It prints totals only.

* The ordinary controls use the frozen ContactsProvider2.queryLocal DATA_ID branch. Its URI predicate still selects the current value after replacement or account movement and sees no row after deletion. The test supplies a minimal data table and a query builder adapter. It does not run Android's complete view, permission checks or SQL validator. No stock source changes are generated.
* The experimental route uses the pinned [redirected query](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/app/RedirectedContentProvider.java) and [scoped queryInner](https://github.com/GrapheneOS/platform_packages_providers_ContactsProvider/blob/7f1cf78020da7267556e1cad40a82bcf67674866/src/com/android/providers/contacts/ScopedContactsProvider.java). The transform returns two donor strings in memory. It removes the authority overrides, type forwarding, broad queries, identity clearing and special call handling. The harness runs the transformed entry methods, caller checks and SQL. Android supplies none of the test identity or package information. Fixture classes supply the raw Binder, package, state, time, URI matcher and cursor inputs.
* The SQLite tables use the relevant pinned ContactsDatabaseHelper column declarations and primary keys. Cases include local null accounts, a different account with identical labels, merged contacts, deleted raw rows, a changed dataset, replacement under the same owner, wrong MIME, changed value, IDs above 32 bits and an unrelated row change. Negative controls include ambiguous or shared UIDs, wrong users, altered projections, caller predicates, profile routes, state edits and revocation during the read.

## Boundaries

Only the fixture can supply a pending snapshot. It binds one Owner package and UID, data, raw contact, aggregate contact and account IDs, account fields, versions, selected value and deadline. Only the exact data URI with a single data1 column and no caller query options is accepted. The request must also match an enabled, canonical single-number selection. The route checks caller and package state before and after the database read. A fixed parameterized join returns a constant if every field matches. The new cursor receives only the snapshot value. A compare-and-set allows one successful consumption. A failed check on a matching request invalidates that snapshot too.

Do not package this route. It has no trusted grant issuer, package installation identity, account incarnation, dataset generation or atomic revocation protocol. A delete and identical recreation, or a revoke and regrant entirely between checks, can be indistinguishable. A matching request from a wrong caller can consume the single test snapshot. The SQL uses private tables with synthetic bound values, so integration would require provider owner review, lifecycle checks and protection against private values appearing in diagnostics. The host does not test real caller identity, concurrent transactions, visibility filtering, cursor transport, observer events or alternate authorities.

The next gate is an Android instrumented experiment with a trusted selection event and explicit invalidation on package, account, database and grant changes. Prefer the existing picker for one-off sharing. Keep ordinary permissions denied and all custom routing disabled until the platform can enforce those boundaries.

## What linked rows can reveal

The [metadata reproduction](play-contact-provider.md) found that a merged sibling's source ID remained in the aggregate lookup key. A one-number grant should expose the selected value alone. Contact permission remains unnecessary for manual entry.
