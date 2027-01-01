# Restricted companion APK with configuration 179

**Host only. Play remains disabled.** [The builder](../../scripts/play-merge/sdk-inert-current/build.py) compiles the restricted 1009-based companion Kotlin and Java sources with the v179 installed-holder reader and both revised Binder contracts. It leaves the [embedded v170 build](play-sdk-inert.md) intact. Keep the unsigned APK private. No signing, installation, activation or release is part of this check.

## Replay

Use the pinned SDK 36 checkout and stock output, a retained [joint build](play-sdk-joint.md) directory containing both `work/` and `ref/`, and the revision 7 host build, historical signed catalog and v179 holder cache from [the delivery check](play-sdk-delivery.md). The joint run must retain the SDK sources, generated contracts, parcel support, minimal compiled resources, Java system image and Kotlin support closure. The builder checks their contents and compiles fresh app classes. Run offline from the project root with a private scratch parent outside all inputs and the repository.

```sh
set -eu
umask 077
out=$(mktemp -d "$SCRATCH/current.XXXXXXXX")
python3 -IB scripts/play-merge/sdk-inert-current/build.py \
    "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$out"
sha256sum "$out/inert-current-unsigned.apk"
```

Two clean compilations in separate temporary directories must produce the same pinned APK before export. The recorded unsigned result was 246,230 bytes with SHA-256 `5a961676e9bccf9caf09f05c300df99b67b60fb7b1074ae69c97404db07325ff`. Its single DEX was 237,268 bytes with SHA-256 `587b07ceafa3da17649ea890fcbde4e3d9d9c5bd3703c3cb2a6f05996570ebd2`. The other five entries are a manifest, three drawables and the resource table.

## What changed and what passed

- The build removes asset initialization and the two obsolete asset classes. The Kotlin startup and configuration refresh methods retain their caller checks. Both request a fresh authenticated selection before returning the fixed v179 measurement. The Core-specific entry delegates to the checked startup path. A missing, stale or changed holder has no fallback to an embedded asset or a previous result.
- The host reused the signed historical holder check, six parser controls and 83 delivery rejections, including removal after success. PackageManager state is simulated. The signed artifact, parser and byte comparisons are real. The v179 decoder rejected all 64 one-bit changes, zero, the older token and layout mismatches.
- The platform and SDK sides matched on five interfaces and 32 transactions. The two startup interfaces use StartupV2 and the ordinary client interface uses ReducedV1. Eight mixed startup contract controls failed as intended. Eight additional mutations of the final DEX or disassembly evidence were refused, covering descriptors, role checks, metadata reads, revalidation, parsing, token and identity checks.
- D8 and TraceReferences passed against SDK 36. Dexdump found 238 class definitions. Against 48 stock boot DEX inputs, the Veridex review resolved 485 links to public SDK members, including 13 through SDK inheritance. One additional reflective reference was the public SDK_INT field. These are static checks on this exact output.
- AAPT2 verified the disabled application in synthetic package `org.example.inertcore`, backup off, zero declared components, queries and permissions. The DEX retains unregistered classes. The reviewed identity gate still returns false for every candidate.

## Runtime limits

No application code was launched on Android. The host checks cover generated interfaces and selected instruction sequences. They do not authenticate a live peer, probe a callback, establish package visibility or prove Binder behavior. A future active design needs a separate identity review, narrowly scoped holder visibility, bounded off-main-thread verification, and live replacement and removal tests. A descriptor cannot establish a caller's identity. The measurement is a fixed projection of the authenticated configuration. It provides no full compatibility engine, install privileges, working Google apps or 1011 service transport.
