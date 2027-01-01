# Offline Lineage build graph for the disabled preview

This checks whether the product configuration and build graph can be
generated with the [disabled preview](play-preview.md) on a frozen
LineageOS 23.2 source tree. The only requested Make target is `nothing`.
Graph generation can compile host bootstrap tools and consume many GiB
of scratch space. It does not establish that any APK, framework, image or
update package builds, boots or passes compatibility tests.

## Inputs

Use an ordinary user on a trusted Arch-style Linux host with a merged
`/usr`, Python 3, Bash, util-linux, bubblewrap, user namespaces and OverlayFS.
The run needs a local writable filesystem with room for fresh Soong output.
Use an immutable, independently verified, key-free source snapshot with no
concurrent writers. The helper pins critical build inputs and preview
changes. It cannot authenticate an entire Android tree, the host or its
tools, or discover every possible location of a secret.

* `SOURCE` is a dedicated read-only mount or a SquashFuse mount.
  Use a source snapshot with no nested mounts, checkout metadata, old output
  or project signing material. The usual private vendor key directory must
  be absent or empty. The build variable for AVB points only at the pinned
  public AOSP test key to satisfy BoardConfig's file check.
* `PREVIEW` is the owner-only output of `preview.py`. The helper calls
  `preview.verify` to recheck the pinned inventory, lower paths and protected
  files. The three graph substitutions are separate from this overlay.
* `PRIVATE_XML` is the existing frozen revision manifest from the matching
  snapshot. Supply a single-link regular file owned by the invoking user
  with mode 0400 or 0600. The runner checks the exact SHA-256 in
  `graph/run.py`. It never fetches repositories or regenerates this file.
  A contributor without this private input cannot reproduce that snapshot.
  Review a replacement independently before changing any pins.
* `SCRATCH` is an existing owner-only directory, preferably mode 0700, on
  local storage. Keep all four inputs separate and outside the repository.
  Use canonical paths containing letters, numbers, slashes, dots, underscores,
  plus signs or hyphens. The runner rejects symlink paths and mount separators.

Never publish the XML, local snapshot, scratch tree, generated files or logs.

## Validate first

From the public repository root, run the dry check and the test suite.

```sh
p=scripts/play-merge/graph
python3 -IB "$p/run.py" "$SOURCE" "$PREVIEW" "$PRIVATE_XML" "$SCRATCH"
python3 -IB "$p/test.py" "$SOURCE" "$PREVIEW" "$PRIVATE_XML" "$SCRATCH"
```

The first command checks inputs in memory and syntax-checks the namespace
script. The second also stages temporary extras under scratch, exercises
rejection paths and intercepts the launch command. Neither starts Android
build tooling. Five dry tests passed on the 363-file preview with inventory
digest `c6b35643955bee97144701af9eed992e5e5a66d100fc84d7f205d9ea54f75d8c`.
All three generated files matched the reviewed local graph inputs byte
for byte. The public wrapper then completed the offline Soong and Make
graph for `lineage_tiro bp4a userdebug` in 5 minutes 20 seconds. This was
a fresh output directory with no access to the release keys. The Android
build reported its nested jail unavailable inside the outer sandbox.
The outer mount and network namespaces remained in effect. Only the
`nothing` target ran. APK packaging and device startup are untested.

## Explicit graph run

```sh
python3 -IB "$p/run.py" "$SOURCE" "$PREVIEW" "$PRIVATE_XML" "$SCRATCH" --run
```

The runner creates a fresh private directory under scratch. It checks the
source and resulting makefile hashes. The manifest task reads its pinned
XML prerequisite in place of calling Repo, retaining the original proprietary
filter. The product makefile omits the inherited stock build description
and fingerprint overrides. An empty `out` directory serves as a mountpoint.
These substitutions exist only in the disposable graph layer.

The runner uses private user, mount and network namespaces. OverlayFS
combines the graph extras, verified preview and frozen source read-only.
Bubblewrap isolates process, IPC, host name and network state, clears the
environment and drops capabilities. It supplies host tools, minimal synthetic
account files, CPU metadata and private temporary, home and output directories.
No host home, production key mount, phone or network connection is required.
A failure to establish isolation stops the run. Do not retry unsandboxed.

The script checks the product and calls the pinned selection helper directly
to avoid automatic device syncing. It rejects an unexpected kernel build
request. It checks `lineage_tiro`, `bp4a` and `userdebug` before running
`m -j6 nothing`. It accepts no additional targets. Success requires a zero
exit and a completion marker written after the graph command. Inspect the
private `graph.log` inside the printed scratch child for configuration or
bootstrap problems. Namespace mounts disappear when their processes exit.
Only that fresh child needs removal after reviewing the result.
