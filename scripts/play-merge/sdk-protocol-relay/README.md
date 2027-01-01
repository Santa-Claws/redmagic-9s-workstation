# Forwarded client handle on Android 16

Use the [two-UID trial](../sdk-protocol-trial/) prerequisites and the same private host inputs. This extension rebuilds that pair and retains its exact receiver. A new client replaces the earlier client for this experiment only. The third app runs an ordinary bound service. The client also hosts a private isolated service. Both use the same Relay implementation. No package requests permissions, and no real Play role is enabled.

From the repository root with an existing private scratch directory and a fresh output path, run

```sh
set -eu
umask 077
set -- "$BUILD"/companion.*
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-protocol-relay/build.py \
  "$FROZEN" "$STOCK_OUT" "$BUILD" "$1" "$SCRATCH/triple"
```

The build checks all three unsigned APK hashes before export. For a separately approved Owner test ensure all three packages are absent beforehand. Sign the fresh receiver, client and relay together using a single disposable signer. The package prefix is `org.redmagicworkstation.protocoltrial` with suffixes `.receiver`, `.client` and `.relay`. The same version code and client name as the earlier pair make accidental reuse possible. Verify all three installed APKs before running.

Launch the explicit component `org.redmagicworkstation.protocoltrial.client/org.redmagicworkstation.protocoltrial.Run` with action `org.redmagicworkstation.protocoltrial.RELAY`. Read the activity screen or its own dump within 12 seconds. Remove all three test packages after the run.

`RELAY_TRIAL PASS` requires three distinct ordinary UIDs, matching signatures and successful use by the original client before and after each forwarding attempt. Both services receive that same remote handle. Both must be denied direct acquisition, use with the relay name, impersonation of the original client and a file proxy request. The ordinary relay has to reach the receiver's explicit pair rejection for direct lookup, honest use and file proxy. Impersonation must fail before that rejection. For the isolated process the system itself can reject provider access. A security denial there does not identify the rejecting layer. The transaction tests cover the two synchronous methods only. Missing handles, dead services, transport errors and timeout never count as success.

## Device result

On 2027-01-01 two offline builds matched the three pinned unsigned outputs. The unchanged receiver and both peers were signed with the same disposable certificate. All three installed APK hashes matched. On a RedMagic 9S Pro running LineageOS 23.2, `RELAY_TRIAL PASS` appeared on first launch and after force-stopping all three packages. The ordinary third app failed the explicit pair checks even though its signer matched. Neither it nor the isolated process could use the forwarded client handle. The original client still succeeded after both attempts.

All three trial packages and transfer copies were removed. SELinux stayed enforcing. This result covers the diagnostic implementation of the client protocol, including the synchronous checks above. The real Play role remained closed. One-way calls, package replacement, revocation and a real Google client remain untested.
