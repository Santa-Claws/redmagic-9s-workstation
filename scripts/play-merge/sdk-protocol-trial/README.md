# Two-UID SDK 36 protocol trial

This builds two unsigned ordinary apps for a disposable test. It leaves the real companion, its disabled role policy and the [empty receipt trial](../sdk-provider/) untouched.

Start at the repository root. Supply absolute paths to the frozen Android source, matching stock output, [revision 7 host build](../../../docs/development/play-standalone.md) and an existing private scratch directory outside the checkout. Use a fresh output path.

```sh
set -eu
umask 077
set -- "$BUILD"/companion.*
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-protocol-trial/build.py \
  "$FROZEN" "$STOCK_OUT" "$BUILD" "$1" "$SCRATCH/pair"
```

The builder first repeats the [SDK core](../../../docs/development/play-sdk-core.md) checks. It compiles the two generated interfaces on both sides against Android SDK 36. The receiver uses the restricted Kotlin client's two synchronous methods, the caller UID checker, the original BinderUse logic and the checked Kotlin runtime subset. Its process name check targets the synthetic receiver so that private preference reads work on cold start. Notification dispatch is omitted. No service, requested permission, configuration asset, Play role endpoint or Google binary is included. TraceReferences checks both DEX payloads. Both complete unsigned APK hashes must match before export.

For a separately approved test, use one disposable signer for both APKs. Neither package should exist already. In Owner, the explicit component is `org.redmagicworkstation.protocoltrial.client/org.redmagicworkstation.protocoltrial.Run` and the required action is `org.redmagicworkstation.protocoltrial.RUN`. Read the on-screen result within 12 seconds or the activity's own dump. No input data is required.

`PROTOCOL_TRIAL PASS` means both authority and URI calls obtained a remote client handle with the expected descriptor. Ordinary synthetic interface use returned zero before and after denials for a wrong caller, location redirection and the file proxy. Malformed calls and the role request also had to fail. The receiver checks the pair at acquisition and again on each transaction. The test does not exercise a third UID receiving a forwarded handle, a real Play client, OS startup injection or a signed policy. Remove both test apps when finished.

## Device result

On 2027-01-01 the receiver and client rebuilt with byte-identical unsigned APKs. Both used one disposable signing key, with v3 signatures and the expected manifest, resource table and DEX. The installed files matched the signed APKs. The RedMagic on Android 16, Owner 0 returned `PROTOCOL_TRIAL PASS` after installation and again after both app processes had stopped. Each run used both forms of client lookup, rejected all 24 malformed requests and the role request, and tested both synchronous transactions on each handle. The client activity took 124 ms and 120 ms to launch. These times describe Android activity startup only.

Both apps were removed after the test and verified absent. SELinux was enforcing before and after. No Play process, system service, root grant or routing change was required.
