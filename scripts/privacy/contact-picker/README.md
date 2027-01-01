# Disposable contact picker trial

**Host checks passed. Android runtime untested.** This extends the original single-row checker into a two-pick trial. It measures the lifetime of a temporary read grant for an ordinary app that implements Android's phone-number picker. It cannot supply a contact list to Instagram or enforce Contact Scopes. Keep Instagram Contacts access denied.

## Build offline

From the repository root, use a frozen Lineage 23.2 tree, its matching host output tree and an existing private scratch directory outside the repository. The host needs Python 3, Java 17 or newer, and the pinned Android tools in those trees. The output directory must be new.

```sh
export TMPDIR="$PRIVATE_SCRATCH"
python3 -IB scripts/privacy/contact-picker/build.py "$FROZEN" "$STOCK_OUT" \
  --output "$PRIVATE_SCRATCH/trial"
```

Omit `--output` to discard both builds. For just the host checks run `python3 -IB scripts/privacy/contact-picker/test.py "$FROZEN"`. The builder runs that check, pins the SDK and build tool inputs, compiles against public API 36, runs D8 and TraceReferences, checks the linked manifest, then compares two independently packaged unsigned byte streams. No keys, signing, alignment, installation or device commands are involved.

The reviewed run passed 28 URI and grant validation cases plus 69 environment, access and timing checks. These simulate the permission and query results in Java. The unsigned builds had identical SHA-256 `05c03223de84d1b8e49a0f5b30875d9c076e109bbfc44cd814b123451433f5b6`. Existing and in-repository output directories were refused.

## Disposable lab only

Use only a new, offline AOSP emulator with no accounts, SIM data, sync, restored data or personal entries. This test-only app requires API 36, system user, userdebug, ranchu hardware, product `sdk_phone64_x86_64` and primary ABI `x86_64`. The operator must confirm the synthetic lab in the launcher. Build properties cannot prove that an emulator is empty. Do not use a personal emulator or a phone. The launcher and private receiver ignore external data for row selection. The picker must be the system Contacts app's exported `ContactSelectionActivity`.

The test expects exactly two synthetic local contacts in the pre-seeded test image. A separate lab fixture must establish the following phone **Data row** IDs and exact stored strings. Contact IDs and raw contact IDs are different. On a clean database a fixture can insert one raw contact, its structured name and then its phone row for each entry. Confirm the assigned IDs from those inserts. Stop if they differ. Never clear a real address book, scan existing rows or grant the checker Contacts access.

| Label | Data row ID | Phone data1 |
| --- | ---: | --- |
| Alpha | 2 | 2025550101 |
| Beta | 4 | 2025550102 |

In a separately approved lab session, use a disposable test build of this package. Test cancellation first, then start fresh and choose Beta when asked for Alpha. Both must stop without success. Start fresh again, confirm and choose Alpha. When prompted, choose Beta. Record only the final status and the two elapsed times. Discard the emulator after the run.

## Reading the result

* The checker requests no permissions and has no writer. It uses two fixed local URIs. Before each pick, neither URI can have a read or write grant. Both exact queries must throw a security exception.
* A successful pick must return only the expected data URI and a read-only, non-persistable, non-prefix grant. The provider matches the phone MIME type and fictional value as selection arguments. The checker requests only the ID column and counts rows. The withheld query must still throw a security exception. A null or empty cursor is inconclusive. Reversing the roles checks that both rows exist and are readable when deliberately selected.
* The private receiving activity returns only an elapsed-clock timestamp and a status. Starting immediately before its finish call, the launcher allows up to five seconds for the grant to disappear and both probes to be denied. It checks at roughly 50 ms intervals. A separate UI timeout handles a slow provider. The durations include activity transitions, scheduling and both queries. They bound the first observed denial and cannot establish a precise revocation instant. A timeout does not cancel an already blocked Binder call. Activity recreation interrupts the test.
* No result URI, address-book value or cursor contents are logged, persisted, copied or forwarded by this app. Android and the picker may maintain their own diagnostics. The trial does not measure other rows, copied information, force stop, persisted grants or general provider enforcement. A security exception can also indicate an environmental failure. Runtime verification requires the controlled two-row fixture to remain unchanged throughout.
