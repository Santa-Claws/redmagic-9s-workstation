# SDK 36 companion dependency experiment

Reproduce this audit as part of the [SDK app build](play-sdk-app.md). The [protocol subset](play-sdk-core.md) has its own passing linkage check with a narrower dependency set.

**Blocked for packaging.** The disabled companion passes a host-side direct reference check with a separate library DEX. Its libraries still contain reflective references to restricted Android APIs. No executable APK is produced. The disabled resource shell, production sources, boot classes and phone remain untouched.

## Reproduce

Use the exact SDK app replay and [linked resources](play-sdk-package.md) in a private lab. Supply the read-only frozen tree, stock Lineage out directory, SDK app stage with app.jar, relocated.jar and compat.zip, and linked resource work directory containing gen. The hook expects absolute paths and a fresh runtime directory name. To replay separately from the repository root, use a private TMPDIR with at least 100 MiB free and the four variables below.

```sh
python3 -IB - "$FROZEN" "$STOCK_OUT" "$SDK_STAGE" "$LINKED_RESOURCES" <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copyfile
import sys
sys.path.insert(0, str(Path("scripts/play-merge/sdk-runtime").resolve()))
import runtime
frozen, stock, src, resources = (Path(s).resolve(strict=True) for s in sys.argv[1:])
with TemporaryDirectory() as temp:
    work = Path(temp).resolve()
    runtime.app_inputs(src)
    for name in (*runtime.JARS, "compat.zip"):
        copyfile(src / name, work / name)
    if runtime.verify(frozen, stock, work, resources) != "blocked-reflection":
        raise SystemExit("unexpected dependency audit result")
PY
```

Successful replay means the known blockers were reproduced. The hook raises on drift. Keep all artifacts private. In the SDK runner the same hook writes its diagnostic report to `work/runtime/veridex.txt` until scratch cleanup.

## Static evidence

* Both class archives are pinned by sorted member name and content. The app DEX archive is pinned byte for byte before and after processing. The build uses authenticated stock library inputs and linked AAPT2 sources. It compiles 31 library resource namespaces with real linked values. Soong symbol lists select fields, including styleable arrays and indices. No placeholder R values are substituted.
* The 9,687 input classfiles include dependencies outside the SDK surface, such as the SettingsLib metadata provider. Bundling all of them would expose those dependencies. TraceReferences derives explicit keep rules from the exact app DEX. Without those rules the first subset missed five methods. R8 then shrinks classfiles with app roots, resource classes, app layout and navigation roots, Parcelable creators, annotation types and Android coroutine service providers retained. Optimization and renaming stay off. Two unreferenced Error Prone compiler annotations tied to javax.lang.model are excluded from blanket retention. The SDK core system-module jar is a build-time input to the classfile step only.
* The original 218 app DEX definitions stay separate. The R8 copy of the app is discarded. D8 converts 2,561 dependency classfiles to 2,757 DEX definitions including synthetics. The check rejects duplicate definitions and checks both complete type tables, including annotation references. Only the exact D8 dalvik.annotation metadata set is outside the app, dependencies and public SDK. Service metadata and other Java resources are staged separately, with both named coroutine providers checked against DEX definitions.
* TraceReferences checks both actual DEX archives together against the public SDK alone. No direct missing types, fields or methods were reported. Stock Veridex additionally reports 2,720 SDK-labelled linking references and 311 invalid classifications including inherited members. The latter require review. Static linkage cannot prove dynamic dispatch, resource inflation or component lifecycle behavior.

## Blockers

Of the 34 Veridex reflective names in the dependency DEX, 26 have restricted flags, including two blocked InputMethodManager fields. Three are unresolved. Five carry an SDK label, but SettingsThemeHelper accesses android.os.SystemProperties, a class absent from the public SDK jar. These are static findings. Some legacy paths may never run on API 36. The check neither authorizes nor suppresses any of them.

A diagnostic optimized API 36 R8 pass on the library subset still found ViewGroup.makeOptionalFitsSystemWindows, AbsListView.positionSelector and Thread.getUncaughtExceptionPreHandler. This experiment put app classes on the classpath only, so it could also have deleted behavior required by app subclasses. Its output is excluded. A blanket view-constructor rule pulled in unavailable optional window APIs.

Next steps include replacing SettingsLib-only UI dependencies where feasible, reviewing the precise AndroidX and coroutine fallback paths against public APIs, and testing actual XML inflation, provider discovery, parcelables and app callbacks under isolation. The dependency sidecars are never merged into the resource shell. This evidence does not establish Play compatibility, a working sandbox or permission to install.
