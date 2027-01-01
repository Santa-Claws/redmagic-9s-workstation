# Privacy review for disabled Owner startup

The [offline layer](../../scripts/play-merge/services-privacy/stage.py) removes sensitive diagnostic arguments from the [Android 16 services source](play-services-source.md) before any future startup trial. It has no device or release effect. It produces a separate source tree with a new inventory. The original checks still apply to the original input.

## Findings

In the reviewed input, paths below are relative to `frameworks/base/core/java/com/android/internal/gmscompat` unless otherwise specified.

* `GmsHooks.java:161–166` logs an uppercased SSAID as a serial. Changing case retains a stable identifier. The derivative removes the log, preserving the existing gated return value.
* `GmcPrivSettingsHooks.java:50`, `flags/GservicesFlags.java:30` and `flags/PhenotypeFlags.java:49–50` expand bundles. `flags/GmsFlag.java:212` includes a previous value. The new diagnostics omit these arguments entirely. The change also eliminates intent inspection inside the verbose `GmcDebug` helpers and stack printing in `PlayStoreHooks.java:357`.
* Twenty warning and error sites now emit fixed messages without exceptions or values, including a warning in place of the printed stack. Dynamic debug calls are omitted. Constant messages may still reveal that a particular operation ran or failed.
* Edits cover the two compatibility packages and 16 individually selected statements in 12 adjacent files, including Android's service, activity and package installer code. The test checks that their opening lines are absent from the corresponding frozen stock sources. This is a pinned source transformation. It makes no general guarantee about other Android logs, system server, the companion, thrown exceptions, or later upstream versions.

## Startup boundary

`android/app/Instrumentation.java` calls `android/app/compat/gms/GmsCompat.maybeEnable`. Its compiled body returns immediately. Neither the enabled nor client eligibility field has a compiled assignment, and the package eligibility methods return false. The activity missing-app path requires client eligibility and `GmsHooks.maybeOverrideBinder` checks enabled or client state before looking up a binder. The reviewed overlay contains no direct `GmsHooks.init(` call.

Keep those guards. The dormant `GmsHooks.init` starts a handler thread and calls `GmsCompatApp.connect`. The permanent binding path in `util/SynchronousServiceBinding.java` uses automatic service creation and can affect process priority. Removing logs does nothing to bound those operations. Any future session must separately review the binding flags, foreground requests, failure handling and teardown before enabling startup. No permission, binding, manifest or privilege changes are part of this layer.

## Offline replay

Use absolute canonical paths, the frozen lab and matching output jars. Set `SOURCE_RUN` and `NO_LOCATION_RUN` to the respective private run directory names for [source staging](play-services-source.md) and [stock location](play-services-no-location.md).

```sh
umask 077
work="${LAB:?}/companion-lab"
tree="$work/services-source/${SOURCE_RUN:?}/tree"
prior="$work/services-no-location/${NO_LOCATION_RUN:?}"
scratch="$work/services-privacy"
mkdir -p -m 700 "$scratch"
tool=scripts/play-merge/services-privacy
python3 -IB "$tool/test.py" "$LAB" "$tree" "$prior" "$scratch"
```

To retain a derivative for inspection, run `python3 -IB "$tool/stage.py" "$tree" "$scratch/review"` once with a fresh destination. Its `tree/` and sibling `inventory.json` use the input format. The SHA-256 inventory pin changes from `638aae0333a8d04dfdf6bfe2303ab5ee6be0e566ab85c78b973152fc6b0f6dc7` to `98a70a3135f710275dfbdeb3fc7899c0c42aaaa14b527f64a036ee874d4772bb`.

The host replay changed 29 Java sources and retained 127 other files. It rejected startup drift, diagnostic drift, a symlink, a missing file and an existing output directory. Compiling 109 core sources and 11 generated Java files yielded 836 classes. The stock framework jar supplies ContentResolver. Javac reported 73 warnings including missing Kotlin annotation enum metadata. The tests inspect source, class constants and startup bytecode. They do not run Android, rebuild the server, inspect live logs or prove that activation is safe.
