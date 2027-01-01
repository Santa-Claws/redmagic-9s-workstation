# Android 16 transport and permission cache lifetime

The [minimal projection](play-sdk-projection.md) can be copied through the real Java writeToParcel and CREATOR methods from the disabled joint framework build. Their permission cache is process-specific. A disabled reader leaves it null. Publishing that object to a live flag reader would be unsafe.

## Results

The [three regression tests](../../scripts/play-merge/sdk-transport-state/TransportTest.java.in) ran on a simulated API 36 runtime. Eight compiled class files are pinned, including GmsCompatConfig, GmsFlag and the StubDef creator dependencies. The host supplies a synthetic consumer context and invokes the checked permission guard source. No live account, real grants, installation or IPC service is involved.

* Two consecutive enabled reads recovered the reviewed version, ceilings, 33 boolean flags, two strings, six component records and the FIDO defaults. Both copies passed the five synthetic grant combinations, totaling 330 boolean applications, 20 string applications and 60 self-permission checks. Mutating old maps did not change subsequent reads.
* A disabled read did not touch the app context. Invoking the self-check method on that copy reproduced a null dereference. Reconstructing it in an enabled context rebuilt an empty cache. A cache-only value added in the source process never crossed the boundary.
* A deliberate test-only mapping with two fictitious package names populated the enabled consumer's own cache only. Mutating the decoded map did not mutate the derived set. A fresh read reflected that change. Never publish disabled instances or reuse another consumer's derived state. Keep the live path closed.

The fixture checks Java-level behavior against Android 16 classes. Robolectric provides simulated native Parcel storage. A passing result establishes neither byte compatibility across devices nor a safe way to accept privileged policy from an app. This projection omits multiple GmsCompat policy fields.

## Reproduction

Prepare the [offline host dependencies](../../scripts/android-lab/) once. Use the same frozen tree, joint build and authenticated v179 inputs as the [projection check](play-sdk-projection.md). Keep the host dependency cache separate from the configuration cache and private scratch.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-transport-state/test.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT_CLASSES_ROOT" "$BUILD" "$CATALOG" "$CACHE" "$HOST_DEPS" "$SCRATCH"
```

The runner revalidates the dictionary before compiling the host fixture and leaves all Android source, APKs and signing material untouched.
