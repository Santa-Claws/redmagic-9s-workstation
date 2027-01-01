# Contact Scopes and linked contact metadata

**Host reproduction only.** Keep Contacts denied for Instagram and leave in-app contact uploading off. This test concerns a disabled port. It establishes neither a phone disclosure nor Instagram's query behavior.

The [one-number experiment](play-contacts-provider.md) requires a single `data1` result. This check tests why the projection matters even if the correct data row passes every selection check. It starts *after* row authorization, with a synthetic selected value from account A. A second raw contact from account B joins the same aggregate contact, then leaves it. An unrelated third contact stays separate throughout.

| Request | Result in the pinned host replay |
| --- | --- |
| Only `data1` | Only the selected value, unchanged across the merge and split |
| Distinct Data projection including lookup and sync columns | Photo URI cleared. The aggregate lookup key and all four data sync fields remained |
| Non-distinct Data projection, ordinary and restricted | Same metadata, plus dataset and backup ID. Source ID cleared. Account name cleared on ordinary, omitted from the restricted map |

**The lookup key contained both synthetic source IDs while merged.** Before and after the merge it contained only A's ID. B's number and unrelated C's ID never appeared. A column denylist that clears the source ID still leaves identifiers in derived fields. The [donor cursor copy](https://github.com/GrapheneOS/platform_packages_providers_ContactsProvider/blob/7f1cf78020da7267556e1cad40a82bcf67674866/src/com/android/providers/contacts/ScopedContactsProvider.java#L196-L255) also skips raw-contact sync columns (`sync1` through `sync4`). Data sync columns have different names (`data_sync1` through `data_sync4`). Their contents depend on the sync adapter.

## Replay

Use the pinned source cache from [the provider check](play-contacts.md), the frozen Lineage tree with SDK 36 and JDK 21, and an existing private scratch directory with mode 0700.

```sh
python3 -IB scripts/play-merge/contact-provider-check/check.py "$FROZEN" "$SCOPES" "$PRIVATE_SCRATCH"
```

The run passed 12 metadata reproductions and six narrow controls across three snapshots. Passing requires reproducing the limitation. No phone data, package installation or network is involved.

The runner pins seven inputs. Under `packages/providers/ContactsProvider/src/com/android/providers/contacts`, it compiles `ContactLookupKey` and extracts `aggregation/AbstractContactAggregator.computeLookupKeyForContact`, `ContactsDatabaseHelper.isInProjection`, and the non-SIP Data map choice from `ContactsProvider2.setTablesAndProjectionMapForData`. It retains only the relevant direct column entries and submaps, using the frozen `ProjectionMap` implementation. The donor row copy runs up to the notification URI handling. Android constants come from SDK 36.

SQLite runs the ordered raw-contact query and selected row join on a small in-memory schema. The host supplies cursor adapters, synthetic metadata, both restriction states and the chosen row. The keys use URI-safe characters and non-null source IDs. The replay omits display-name fallback, the full SQL views, Android aggregation triggers, identity, grants, provider dispatch, extras and observers. It never establishes that an unselected row would be authorized. Whole-contact and group grants can intentionally cover an aggregate, which differs from sharing a single value.

For one-number sharing keep the exact projection and snapshot checks. Reject unsupported columns, predicates, aliases, sorting and extras before dispatch. Build the result from approved fields only. Before permitting any broader projection, verify changes to aggregate membership, lookup keys and account metadata with an isolated on-device synthetic provider test. A caller choosing a narrow projection voluntarily offers no guarantee against a different caller requesting more.
