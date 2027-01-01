# Android 16 dialog regression

Run this host check using the frozen tree, the shared Android lab's private offline dependency cache and a separate private scratch directory. The staging hook in `stage.py` takes an empty temporary source directory. The shared runner verifies dependencies and uses JDK 21, the API 36 Robolectric framework and an isolated Bubblewrap process with no network.

```sh
python3 -IB test.py "$FROZEN" "$HOST_DEPS" "$SCRATCH"
```

The first test exercises the disabled helper. Its empty signer pin keeps the preference hidden even for the expected package. A forced row click cannot open a dialog or reach a policy service. The only adaptation to this copy redirects static policy constant imports to declarations extracted from the pinned Lineage source.

Two separately named classes use a synthetic package and a one-byte test signing identity within the simulated process. The older click handlers are reconstructed from the reviewed helper and checked against the previous source digest before substitution. Neither test class belongs in an APK.

## What the 19 tests establish

* The old code can process Cancel and a queued positive callback before its dismiss listener clears the reference. With the main looper paused, enqueue both clicks and drain it. The old helper must make exactly one simulated write. The revised helper must make zero. It clears the reference on Cancel and checks that the matching dialog is still showing.
* A direct dialog cancellation or activity pause before processing a queued positive callback also prevents the write. Two positive clicks produce one request with the expected UID and bits. An obscured touch fails the Android button security filter.
* The confirmation rechecks package version, signer, UID reuse and sharing, INTERNET declaration, VPN service and provider state, VPN app-op authorization, current target and preexisting policy. Each tested change rejects the request.

Robolectric runs the framework Activity, AlertDialog, button and manager methods. A test Activity mirrors the Settings pause hook. Package and signing records use the in-memory package manager and signing shadows. The Settings UID is simulated. The Binder service endpoints and raw app-op response are test doubles. Preference and resource aliases cover only event dispatch and dialog construction. Check the actual Settings integration and resources separately with the parent overlay tests.

This replay does not measure physical touch timing, actual package installation, the race between final validation and the UID policy call, system-server enforcement, or packet routing. No live policy is changed.
