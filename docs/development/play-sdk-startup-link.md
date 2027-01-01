# Disposable startup peer handoff

[StartupLink](../../scripts/play-merge/sdk-startup-link/StartupLink.java) is a client-side SDK 36 experiment for the [v179 startup contract](play-sdk-startup.md). Its default `measure(Context)` compiles to constant false. No framework calls it. There is no production authority, configurable destination, enrolled key or shipping activation switch.

## Host replay

Use the same local inputs and empty mode 0700 scratch directory as the [framework entry check](play-sdk-entry.md). From the repository root run

```sh
python3 -IB scripts/play-merge/sdk-startup-link/run.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The runner rebuilds the v179 contracts and dictionary, generates the existing independent client [Peer](../../scripts/play-merge/sdk-foundation/peer.py) with a dummy compilation digest, and compiles the adapter alongside the existing caller. It checks the default entry's bytecode, generated descriptor, D8 and SDK references. It creates no APK or signing material.

[Checks](../../scripts/play-merge/sdk-startup-link/Checks.java) exercise the compiled provider predicate against stock framework metadata objects with synthetic values and a test uptime clock. They script the transport and identity observations around the actual handoff sequence and v179 measurement. A valid sequence passed. Fourteen provider mutations and fourteen handoff failures were rejected, including changed UIDs, failed authentication before or after discovery, invalid measurements and release failures. The sequence checks assert the closing step and absence of later operations after each refusal. Binder, process and package manager operations are compile-checked only.

## Explicit fixture use

For a disposable independent-signer build, include only `StartupLink.java` from this directory alongside the caller's existing `Run.java`, `Verify.java`, generated contracts, dictionary and client `Peer.java`. Invoke `StartupLink.trial(this)` from a dedicated worker thread without a Looper in the test activity. It returns a boolean. No manifest, service, receiver or permission changes are needed. Never invoke it during framework startup.

The donor's `GmsCompatApp.java` lines 54–141 obtain a Binder from a provider, retain it and register for death. The joint preview disables that transport. This experiment makes a single attempt against the synthetic holder parser. It holds an unstable provider client until the attempt ends, never retries and retains no proxy. It checks the provider declaration and calls `Peer.require` before acquisition, before requesting a handle, before connecting and after the reply. UID changes invalidate the result. Only a live remote v179 handle, an untouched inert callback and the exact synthetic measurement can pass. The [receiver](../../scripts/play-merge/sdk-foundation/fixture/TrialEndpoint.java) independently authenticates its caller.

These observations do not make package resolution and acquisition atomic. A provider can delegate a Binder, a descriptor cannot authenticate its owner, and rapid replacement with UID reuse can evade snapshots. A late callback cannot revoke a completed boolean result. Synchronous calls may block the worker. The fixture exchanges no sensitive values and grants no authority. It establishes no production peer identity, boot behavior or Play compatibility.


## Application startup on Android 16

The [startup device build](play-sdk-startup-device.md) takes an additional `--cold` option with `--cross-signer`. The synthetic client then starts one worker from [Application.onCreate](../../scripts/play-merge/sdk-foundation/fixture/cold/Cold.java) and has a separate activity for reading one boolean. The ordinary entry point stays disabled. A direct test call on the main thread must return false. A timeout, a second read, or a lost activity fails the harness. The ten-second budget applies to the readout. A blocked Binder thread may remain until the test process is stopped.

For each case the harness verified the exact installed client bytes, checked the Owner at Home, stopped only that disposable client, checked its process was gone and started its `Run` activity with action `org.redmagicworkstation.startupclient.COLD`. It read only the test UID's fresh, fixed result tag. The cross-signer build requests no Android permissions. The holder, server and clients all use synthetic identities.

| Fresh process case | Verified | Rejected |
| --- | ---: | ---: |
| First fully matching install and restart of the server | 2 | 0 |
| Restore known holder twice, known client and known server | 4 | 0 |
| Server missing, holder missing, wrong package | 0 | 3 |
| Altered, differently signed or higher version holder | 0 | 3 |
| Client with different signer, missing history, changed history or higher version | 0 | 4 |
| Server with different signer or higher version | 0 | 2 |

All 18 expected outcomes were observed on the physical device, including successful recovery after the negative controls. The disposable packages were removed. The boolean alone does not identify why a request failed. The separate [retained proxy test](play-sdk-startup-device.md) checks explicit failure categories. This experiment starts after process binding. The early framework entry remains disabled, and there was no Google account, real Store install or system update.
