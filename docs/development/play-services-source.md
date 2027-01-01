# Source staging for the disabled Android 16 profile

This host check turns a pinned [stock-location run](play-services-no-location.md) into one private read-only overlay for a later isolated build. It leaves the repository, stock build and Android device alone. It does not enable compatibility, add an app or alter a security policy.

## Replay

Use the same trusted read-only snapshot, complete stock output and canonical private lab paths as the earlier check. The optional Metalava pass needs unprivileged user and mount namespaces, overlayfs, bubblewrap and spare memory for a temporary output filesystem. Omit `--metalava` to run staging, rollback, membership and ProtoLog checks alone.

```sh
umask 077
WORK="${LAB:?set LAB to the private lab}/companion-lab"
python3 -IBu scripts/play-merge/services-source/test.py "$LAB" \
    "$WORK/services-no-location/${NO_LOCATION_RUN:?set the prior run directory name}" \
    --metalava
```

Use only a run that exits successfully. Each attempt prints a new private directory name under `$WORK/services-source`. The only source layer is its `tree/` child. Keep the sibling `inventory.json` and optional diagnostics private. The manifest contains the original and replacement SHA-256 for each relative path, with null marking an addition. Its SHA-256 is `638aae0333a8d04dfdf6bfe2303ab5ee6be0e566ab85c78b973152fc6b0f6dc7`.

The tree digest under `sdk-joint/overlay.verify` is `300fa75f764e643d97e9fc18f87c71b8eb969bd88d3a4dc56e140054ce6cc63b` for 156 files.

The checker copies only the 75 affected original files to a temporary directory, applies 75 edits and 81 additions and restores the exact originals. It rejects altered bytes, missing inputs, an extra Android.bp and a substituted symlink. The API pass mounts the candidate above stock as read-only layers in an isolated namespace. Exiting drops that view. No in-place installer or rollback command is needed.

## Build inputs

| Destination below frameworks/base | Existing edits | Additions | Stock route |
| --- | ---: | ---: | --- |
| core/java, Java | 55 | 54 | framework-core-sources into framework-minus-apex |
| core/java, AIDL | 4 | 6 | Boot implementation, headers and intdefs |
| services/core/java, Java | 16 | 21 | services.core.unboosted into services |

The donor core/java/Android.bp and stock-identical ContentResolver.java are omitted. The service files move from the prior isolated `src/` root to Android's real service source root. No generated classes, tests, new boot jar or location module edits enter the layer.

The check pins the Android.bp files and boot and system server configuration. It checks existing paths against the stock javac and Turbine response files and 47 AIDL rules on each of three boot targets. For new paths the evidence is the pinned inventory and reviewed filegroup globs in core/java/Android.bp lines 17–41 and services/core/Android.bp lines 10–27. A new Soong graph still has to confirm their selection.

Four service inputs take the AM/WM route through services.core.protologsrc. The actual Android 16 ProtoLog tool transformed 415 sources. All four candidate files survived unchanged. All other files and the generated implementation matched stock after replacing the generated implementation class identifier, which depends on the input list and groups jar path in ProtoLogTool.kt lines 96–104. Parallel runs sometimes varied spacing inside generated statements in unrelated WindowManager files. The replay selects one worker and keeps byte comparisons strict.

## API boundary

The optional pass uses the [API replay](play-api-replay.md) with authenticated stock graph edges and tools. It adds the 60 new core inputs to each sandbox. Of those, 25 Java sources below android/ enter the response file, 29 internal Java sources are available for resolution and six AIDL sources join the last Binder shard. It regenerates all 47 Binder source archives and runs the original four non-updatable Metalava commands sequentially. This reconstructs source membership without claiming that regenerated Soong will order or shard files identically.

On this profile all four commands exited successfully. Current and removed signatures matched the original checked-in files byte for byte. All 35 outputs matched under the existing comparison rules. These normalize the absolute workspace prefix on baseline paths and allow moved line numbers in API lint reports only when the diagnostic and source context match. The moved diagnostic counts were 224 public, 241 system, 240 module-lib and 247 test. Existing warnings remain.

This resolves the source placement, AM/WM transformation and signature checks for the reconstructed inputs. The next check is an independent graph generation to compare actual input lists and run the full framework and services targets, including generated sources and downstream optimizers. This test reuses reviewed stock intermediates. It cannot establish that every dependent module rebuilds, that Android boots or that any Google app works.
