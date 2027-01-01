# First-start stopped flag

Build offline from this directory with a new private output path.

```sh
python3 -IB test.py "$FROZEN" "$STOCK_OUT" "$PRIVATE_OUTPUT"
```

The script checks two independent builds, verifies manifest structure, SDK references and ZIP alignment, then writes `first-start-unsigned.apk`. It neither signs nor installs. There are no requested permissions or intent filters. Shell can launch the no-display activity via its DUMP permission, as can other callers holding that permission. The probe ignores all intent content and finishes immediately.

For an approved disposable install, explicitly start `org.redmagicworkstation.firststart/.Probe` in Owner. Observe only tag `FIRST_START` within the temporary UID and test time window. Repeat immediately, then after a confirmed ordinary process death. Keep force-stop separate because it sets the stopped state.

- `APP` followed by `ACTIVITY` indicates a process start. Only a fresh install tests the first launch.
- `ACTIVITY` alone in a complete capture indicates reuse. A restarted process invalidates a warm trial.
- `loaded` samples the application's context. `pm` uses a self-only ApplicationInfo query at application creation and PackageInfo.applicationInfo at activity creation. Both booleans report FLAG_STOPPED. Treat `available=false` or missing events as inconclusive.

On the frozen framework `ContextImpl.java:589–591` reads LoadedApk metadata. This does not expose raw AppBindData. SDK queries can use caches (see `ApplicationPackageManager.java:548–550` and `PackageManager.java:11820–11835`). Distinct lookup paths reduce immediate reuse but cannot guarantee a new system transaction. The result describes this synthetic process only. No package identity or startup policy depends on it.

## Owner measurement on LineageOS 23.2

A disposable release-signed copy ran under a new UID on the ARM64 handset with SELinux enforcing. Before the first start the shell confirmed both stopped and never-launched. A normal background process kill left stopped clear. Force-stop set it again. All four launches cleared it according to the shell. Each cell below shows `loaded / pm`.

| Condition | Application | Activity |
| --- | --- | --- |
| First launch | true / false | true / false |
| Immediate reuse | same process | true / false |
| Cold after ordinary process death | false / false | false / false |
| Cold after force-stop | true / false | true / false |

The installed copy matched the local APK digest. The trial used a disposable signing key, scoped log output to the trial and removed the package afterward. [Bound-state tests](../../../docs/development/play-sdk-bound-state.md) cover the separate framework decision.
