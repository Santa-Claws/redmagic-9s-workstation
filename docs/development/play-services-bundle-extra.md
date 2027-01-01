# Additional framework consumers for the disabled 1011 build

Use a trusted frozen checkout with JDK 21 and the corresponding stock Soong output. Set `LAB` to the private parent of `frozen` and `companion-lab`, `OUT` to the stock output, `BUILD` to the completed services-bundle framework build directory, and `SERVER` to the matching services-bundle-server class directory. Retain the original pinned source input at `companion-lab/joint7/overlay/tree`. The earlier [joint check](play-sdk-joint-extra.md) supplies the Java test extracts and stock input pins.

```sh
mkdir -p -m 700 "$LAB/companion-lab/services-bundle-extra"
python3 -IB scripts/play-merge/services-bundle-extra/test.py "$LAB" "$OUT" "$BUILD" "$SERVER"
```

The replay verifies 127 framework inputs, 885 compiled framework classes, the base patch, 168 server classes, the 312-file input tree and the selected stock files, module and jars. It runs javac without annotation processing and examines output with javap. Temporary class files are discarded. It does not execute candidate classes.

## Observed results

The six stock files and the test selection produced the same 122 class names, nonprivate declarations and JVM descriptors. All six static initializer disassemblies matched after constant pool index normalization. The selection uses donor AlarmManager, MediaProjection, AudioRecord, SubscriptionManager and TelephonyManager with **stock LocationAccessPolicy**. The separately compiled historical LocationAccessPolicy still calls PackageUtils.filterNonSystemPackages even with compatibility disabled. Keeping stock avoids that change to the resource allowlist. This choice applies only to the test.

The replay found matching names, descriptors and static or instance forms for 69 distinct direct member references into the framework and eight back to these consumers. Two Bundle calls resolve through BaseBundle. Removing the MediaProjection getter from an in-memory declaration listing made the check fail as expected. The disabled compatibility class had no static initializer or assignments to its enabled or package ID fields. Both Java test call-site extracts compiled with the matching server. Four Kotlin test exclusions matched PackageImpl methods.

This check covers explicit method and field instructions whose owners occur in the opposite output set. It cannot establish complete JVM access checks, reflection, invokedynamic targets, DEX linkage, APEX visibility or runtime behavior. Full Android tests, Kotlin compilation and device validation remain outstanding. No installation, policy change or Play activation is involved.
