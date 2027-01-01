# Contact Scopes change tests

Run the optional probe after [the provider compilation check](play-contacts.md)
in the same build shell, with absolute paths.

```bash
bash "$here/contact-test/run.sh" "$orig" "$scopes" "$build/classes" "$framework"
```

Exit zero requires reproducing the earlier observations and passing every
adapted assertion. There is no opt-in strict flag. A change to either result
fails the run. The three runs cover four views per snapshot.

| Host fixture | Snapshots | Expected behavior |
| --- | ---: | --- |
| Earlier adaptation with group MIME correction | 14 | Reproduce the three earlier gaps |
| Restricted predicates with synthetic grant-time owners | 20 | Preserve valid grants and reject stale, wrong-type and unbound data grants |
| Restricted predicates with the scratch provider's actual owner helper | 6 | Decline individual number and email grants while preserving whole-contact and group grants |

The runner verifies the pinned scope inputs and uses temporary copies only.
The driver extracts the caller predicate composition block from
`ScopedContactsProvider.queryFiltered` and uses a SQLite callback to answer
owner lookups. Each case starts a new JVM. SQLite retains the synthetic dataset
across cases within a run. The fixture compares the exact returned IDs for
contacts, raw contacts, data and entities. Dispatch remains disabled.

## Changes under test

- The earlier hidden-account compatibility rewrite widened a raw contact
  query from one group member to both. The outer scope still excluded the
  third contact. The adaptation leaves the caller predicate intact and
  parenthesized. Callers filtering for a null account may see fewer contacts.
  Account predicates and other hidden columns still need a supported query
  policy before runtime use.
- A synthetic replacement row with the same number ID and a different owner
  previously matched the grant and selected the new owner's name. Changing
  the row to photo MIME also returned its ID. No photo bytes were tested.
  The adaptation uses the same row ID, original owner and MIME constraints
  in the owner lookup and the final data or entity selection. A photo row
  fails even when the original owner remains correct. Swapping an email for a
  phone fails too. More than 100 individual data entries denies that branch.
- The pinned grant format lacks a grant-time owner. The scratch provider
  supplies no binding, so individual grants contribute no data or parent
  names. Only the synthetic fixture supplies fixed, trusted owner IDs. Never
  derive the owner binding from the current contents of the row.
- Multiple members, overlapping grants, duplicate groups and ordinary compound
  filters preserved the expected IDs. A phone value matching a group ID did
  not grant access. Fresh queries reflected membership changes, empty grants,
  an empty group and a deleted number.

## Limits

Lineage's `ContactsDatabaseHelper` defines the data ID as an autoincrementing
primary key. Deliberate ID replacement tests stale state. It does not establish
reuse after ordinary deletion. Even synthetic owner bindings cannot distinguish
same-owner, same-type row replacement. Whole-contact and group grants still
depend on numeric IDs. Before runtime integration, bind grants to the caller,
user and dataset generation, handle aggregation and replacement, and establish
a consistent snapshot across lookup and query.

These tests use synthetic grant arrays and a simplified schema. They do not
exercise storage, permissions, projection handling, URI grants, observers,
concurrency or actual Android access. Runtime status stays **Not tested**.
