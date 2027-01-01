# Contact Scopes on tiro

**Experimental host probe. On-device behavior is untested.** The reviewed Lineage tree includes the Contacts app's `android.intent.action.PICK` handler. Keep the Android Contacts permission denied for Instagram. Use the picker where an app offers an explicit contact selection. A picker cannot transparently serve an app that insists on querying the address book. No new permission is needed for this probe.

## What compiled

The review5 merge contains package-state fields and persistence code for contact scopes. It has no ContactsProvider changes or calls to `ContactScopes.maybeEnable`. The framework check already compiles five contact and redirection classes. This separate probe adds provider-side coverage. It does not change a provider, manifest, policy or permission on the phone.

Source `scripts/play-merge/contacts.sh` inside `compile.sh` after framework javac. It needs the original Lineage ContactsProvider combined jar and source, the temporary framework classes, JDK, Python 3 and SQLite. Run the encompassing compile with the inputs described in the [merge README](../../scripts/play-merge/README.md). The helper rechecks `scopes.sha256` and pins the original Lineage ContactsProvider2 source. All generated files stay under the temporary build directory.

The probe uses [GrapheneOS provider source](https://github.com/GrapheneOS/platform_packages_providers_ContactsProvider/blob/7f1cf78020da7267556e1cad40a82bcf67674866/src/com/android/providers/contacts/ScopedContactsProvider.java) and [framework source](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/app/RedirectedContentProvider.java). An unmodified compile failed for three reasons. These are the temporary adaptations.

* Lineage makes `ContactsProvider2.createEmptyCursor` private. The scratch copy gives the helper package visibility.
* Lineage makes `ContentProvider.validateIncomingAuthority` private. The probe removes both donor validation overrides and inherits Lineage checks. It disables query dispatch, type forwarding and debug logging. No authority is registered.
* The donor UI helper falls outside the pinned subset. The probe omits the provider's entire `call` override, including default account handling. The inherited stub returns an empty bundle.

The pinned group filter also references `GroupMembership.MIMETYPE`, the column name. The temporary copy compares against the quoted `GroupMembership.CONTENT_ITEM_TYPE` MIME value. Recheck upstream revisions before carrying this adaptation forward.

The scratch provider preserves caller predicates without the donor account
rewrite. The pinned storage has no grant-time owner binding for individual
phone or email rows. The scratch provider declines these grants. Whole-contact
and group selection remain available in the builders. Query dispatch stays
disabled.

## Synthetic checks

The isolated helper uses synthetic grant-time owner bindings for the table below. It passed javac, 24 selections and 20 owner lookups. The Java fixture extracts the adapted selection builders, inlines framework constants and substitutes small arrays, scope inputs and a deterministic owner lookup. Python runs each emitted lookup separately against in-memory SQLite and checks that its result agrees with the substitute. Two fictional contacts include a non-group row whose value matches a group ID.

| Scope | Contact and raw contact results | Data and entity results |
| --- | --- | --- |
| Empty | None | None |
| Whole contact, group, or combined grants | Selected owner only | Name, phone and email. Photo and membership excluded |
| Phone only | Selected owner only | Name and selected phone |
| Email only | Selected owner only | Name and selected email |

These checks cover the synthetic schema and fixed IDs only. They do not exercise Android's provider SQL validator, real storage decoding, Binder identity, cursor output, observers or permission enforcement. Never package these temporary sources.

The [extended host probe](play-contact-test.md) also checks the earlier behavior,
the restricted builders with synthetic bindings and the unbound provider fallback.
It covers changing membership, stale owners, MIME changes and caller predicates.

## Integration gates

1. Keep real read and write access denied to scoped clients. Audit existing grants and shared UIDs. Add a trusted permission UI and a bounded, versioned state decoder that rejects invalid types, counts and truncated data before allocating. The pinned writer limits a package to 100 entries. Enforce that bound during reads too.
2. Design authority routing with caller, package, user and URI validation before any identity change. Review Contacts, legacy aliases, SIM/ICC, direct provider calls, observer notifications and explicit URI grants. Preserve SELinux enforcement. Reject unsupported requests safely.
3. Validate allowed projections, selections, sorting, query parameters and account metadata in a disposable Android test build. Verify no data is returned outside the selection across joins, filters, count queries and cursor extras. Test deletion, ID reuse, contact merging and revocation while clients remain running. Keep diagnostics free of contact data.
4. Only consider a user-facing switch after those tests pass. Keep this independent of GmsCompat rollout and retain Android permission denial as the fallback.
