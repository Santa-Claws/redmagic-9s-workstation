# Core authenticator process coherence

The [account preflight](play-sdk-account-check.md) is tied to the older Core release. A version-only refresh of that helper rejects the authentic new service process but accepts a simulated stale process for the new version. Update both checks together in any future build. This experiment changes only temporary copies.

| Companion generation | Core version | GoogleAccountAuthenticatorService process | Process resource |
|---|---:|---|---|
| 1009 | 263234035 | `com.google.android.gms.persistent` | `0x7f150a1a` |
| 1011 | 264032035 | `com.google.android.gms` | `0x7f150a7b` |

The [replay](../../scripts/play-merge/sdk-process-coherence/test.py) reuses the [reviewed cluster checks](../../scripts/play-merge/sdk-core-flags/receivers.py) to verify 12 signed APKs per edition. It then checks the authenticator itself across the cluster. Both have a single matching service in the base, enabled and nonexported. Both reference `0x7f19000e` for the same `com.google` custom-token XML. The declarations agree with the [server observations for other components](play-services-identity.md).

## Replay

Use the frozen source, corresponding stock host tools and the [historical catalog](play-config.md) with both English ARM64 Core clusters. Supply an existing private mode 0700 directory as scratch. No phone or running Android is required.

```sh
python3 -IB scripts/play-merge/sdk-process-coherence/test.py \
  "$FROZEN" "$STOCK_OUT" "$CATALOG" "$SCRATCH"
```

The test compiles each advisory helper against public SDK 36 and runs its bytecode with synthetic PackageManager and AccountManager answers and actual Core signing histories. Each candidate accepts exactly one reviewed Core version and one process. It also checks that both service lookups and both package snapshots agree on a nonblank base source path. No path is logged or opened. An unobservable path conservatively yields no match.

* The unchanged 1009 reference accepted six cases and rejected 51. Three undesired matches involved an absent base path, a mismatched service location or a different installation location between samples despite equal version, signer, UID and timestamp.
* The original helper rejected both simulated 1011 process choices on the version check. Updating only the version inverted the expected result for both choices.
* Both paired candidates accepted three legitimate snapshots each and rejected 54 cases each. These include crossed versions, process drift at the second service lookup, and the three source location cases.

This is an advisory observation. Paths can be reused and cached observations can agree while stale. A package can change after the last lookup. The test does not prove component visibility to a real caller, the selected authenticator in system_server, a live process, account access or sign-in. It never loads APK code, registers an authenticator, requests permissions or contacts Android. Preserve the system's independent checks and user consent at any eventual account operation.
