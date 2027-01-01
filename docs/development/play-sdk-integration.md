# Signed config to self-managed components across three UIDs

This disposable Owner trial combines the [client protocol](../../scripts/play-merge/sdk-protocol-trial/), [offline holder parser](../../scripts/play-merge/sdk-holder-parser/) and [inert components](../../scripts/play-merge/sdk-components/). It builds three API 36 apps with no requested permissions. Keep the APKs private.

## Boundary

The receiver retains provider methods `0` and `1`. Role lookup stays disabled. Client acquisition returns the existing restricted Binder. The client verifies the receiver, exercises both synchronous calls and checks malformed requests and refusals. The actual client interface has no configuration delivery method.

A separate trial-only provider method `trial.project` repeats the same UID, package and signer checks. It accepts no arguments or extras. Only then does the receiver verify its exact bundled v179 code-free archive, parse the authenticated config and check all six reviewed rows. The only response field is `v179.disabled`, an integer whose low six bits follow the fixed service order in Projection.java. The client accepts only 63 with no other fields. No class name, config bytes, URI or handle is part of this response.

The client checks its own inventory and manifest defaults, disables six nonexported local services in one synchronous batch, checks explicit and effective states and restores defaults in a finally block. It verifies five effective enabled services after restoration. No service starts. The separate probe shares the disposable signer and has its own UID. The receiver explicitly queries both callers so a visibility failure cannot count as the expected package denial.

## RedMagic result

Two runs on Android 16 in Owner passed, including a second run after force-stopping all three processes. Each reported `DENIED` for the unrelated same-signer probe, `PASS` for the verified pair and `DEFAULT` in a fresh client process. Both runs used a disposable signer shared only by the three apps. Each APK requested zero permissions and was checked against the local signed bytes after installation. All three apps were removed and SELinux remained enforcing.

The result covers the test provider, Android IPC and the client's own package state. The six-bit response is specific to the test. It establishes no Google client compatibility or user account behavior.

## Reproduce on the host

Use the same frozen checkout, stock output, revision 7 joint tree containing exactly one companion build, historical catalog and v179 cache as the linked trials. Supply a private scratch directory outside the repository. Python needs cryptography. Nothing is downloaded.

```sh
umask 077
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-integration/build.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT7" "$CATALOG" "$CACHE" "$SCRATCH/apks"
```

The builder repeats the signed split and holder audits, parser and component replay, SDK core validation and generated IPC checks. It reuses the protocol source generators. A host-only fixture runs the actual projection response code with modeled identity, snapshot delivery and Bundle storage. It checks one exact reply, rejection before any read for an unexpected caller, an absent snapshot and twelve enabled or substituted rows. The host never invokes Android Binder, device signature verification or PackageManager state changes. Public SDK reference checks, manifest and payload inventories, alignment and whole-file SHA-256 pins apply before export. Rebuild with a fresh output directory to compare.

## Optional device check

Use only an authorized disposable installation on an unlocked API 36 Owner session. First check that all three packages are absent. Use one fresh non-platform signer for all three, verify the signatures and payloads before and after installation, and confirm distinct ordinary UIDs. No root or permissions are needed. Target one authorized transport. Keep the screen unlocked and avoid unrelated activity dumps, logs or screenshots.

```sh
p=org.redmagicworkstation.integrationtrial
adb shell am start -W --user 0 -n "$p.probe/$p.Run" -a "$p.RUN"
# Expect DENIED. Wait for the activity label before each subsequent step.
adb shell am start -W --user 0 -n "$p.client/.Run" -a "$p.client.RUN"
# Expect PASS. Start a fresh process for independent readback.
adb shell am force-stop --user 0 "$p.client"
adb shell am start -W --user 0 -n "$p.client/.Run" -a "$p.client.RESTORE"
# Expect DEFAULT.
```

Read the label or filter the explicit activity's own dump for `INTEGRATION_TRIAL` only. Allow 15 seconds per step. DENIED requires RPC_PAIR on both client and projection acquisition plus RPC_ROLE on role lookup. A missing receiver, transport error, wrong result, timeout or unexpected denial is a failed trial. PASS requires the full round trip and restoration. RESTORED on the final check indicates leftover overrides and fails the clean restart check. If interrupted, RESTORE can clear a full batch independently of the receiver. Remove only these three disposable apps afterward and verify absence. Removal also clears partial local overrides.

The exported activities allow another app to trigger the fixed local tests. No target or policy is caller-selectable. The probe tests acquisition, leaving forwarded-handle enforcement unmeasured. This trial has no production trust role, early startup hook or ongoing component enforcement. It does not launch Google software, change release admission or establish Play compatibility.
