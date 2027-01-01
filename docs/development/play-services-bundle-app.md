# Companion 1011 against the joined Android 16 framework

**The unmodified app fails to compile.** A reduced diagnostic links both services to their real Binder implementations. It uses hidden framework interfaces and retains code for privileged operations. Keep it separate from the ordinary SDK companion. Nothing here registers a component, grants access or produces an installable app.

## Offline replay

From the project root with the frozen Lineage tree, matching Soong output and [framework bundle](play-services-bundle.md) available, run

```sh
lab="${LAB:?set LAB to the private lab path}"
work="$lab/companion-lab"
python3 -IB scripts/play-merge/services-bundle-app/test.py "$lab" "$work/services-bundle/${RUN:?set RUN to the bundle check directory name}/build"
```

The last argument can be a repeat build with identical contents. The test pins 127 source files, 885 class files and one java.base patch. It checks the local tools and framework inputs against `tools.sha256` and verifies the ordered hashes of the 154 library jars and 66 resource packages from `deps.py`. The new classes come first. No earlier companion, generated bridge archive or supplemental GmsCompat jar enters either classpath. Java also needs the frozen Android 16 framework header for `android.location.LocationResult` used by LocationFudger.

The private directory `$work/services-bundle-app` must be mode 0700. To reproduce the source cache, copy the 95 paths in [source.sha256](../../scripts/play-merge/services-bundle-app/source.sha256) from [GrapheneOS GmsCompat ec766650](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/ec7666502af6011bc3ed0356fa34746bde8e230e) under `cache/`, preserving paths. Place [RedirectedContentProvider.java](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/app/RedirectedContentProvider.java#L103-L106) next to that directory for the negative control. The script checks each digest before copying into disposable scratch and never invokes an upstream build script. Allow about 100 MiB of temporary disk space.

## Measured boundaries

The replay linked all 15 resource XML files with only the manifest header, processed all 24 AIDL inputs and presented the original 24 Kotlin and 30 Java sources to Kotlin. The first pass required exactly nine unresolved references across three files.

| Source and method | Missing platform integration | Diagnostic behavior |
| --- | --- | --- |
| BinderClientOfGmsCore2Gca.showPlayIntegrityNotification | SettingsIntents and AswBlockPlayIntegrityApi | Keep the UID and package check. Reject the action. |
| BinderGms2Gca.showGmsCrashNotification | LogViewerApp | Reject the action before handling any crash report. |
| BaseGosConfigFragment.updatePackageFlag | updatePermissionStateAndInvalidateCache | Reject the entire action before any state write. |

The Java controls compile [GservicesProvider](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GservicesProvider.java) first alone and then with its upstream superclass. The superclass is missing locally. Adding the matching source fails at its override on line 103 because frozen `frameworks/base/core/java/android/content/ContentProvider.java` line 2794 declares `validateIncomingAuthority` private. The test excludes the provider entirely and leaves Android's authority validation intact. There is no redirected Gservices or system flags support in this result.

The reduced run compiled **65 Kotlin and 132 Java classes**, including 15 generated SafeParcel creators, with the frozen AppSearch annotation processor. Bytecode checks cover both service-to-Binder references, the three explicit throws and the retained caller check. The run ends before JarJar relocation, DEX, manifest integration or execution. The upstream library, holder and permission configuration are separate inputs outside this app target.

The next decision is whether Core actually needs redirected Gservices on this build. Before considering any provider, require a design that preserves stock authority, caller, permission and user validation. Separately, [BinderGms2Gca](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L416-L427) still contains privileged settings methods. Compilation establishes no permission to use them.
