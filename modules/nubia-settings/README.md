# Nubia in Android Settings

The existing destination is Settings → System → Nubia settings. This module adds a top-level entry above System in both homepage layouts. It calls the existing NubiaParts activities and registers a search provider. Hardware access stays with NubiaParts.

## Stage the source

Use a clean, disposable LineageOS 23.2 checkout with the matching sm8650-common tree. From the workstation repository root, set ANDROID to the absolute path of that checkout.

```sh
: "${ANDROID:?Set ANDROID to the checkout path}"
work=$(mktemp -d)
python3 modules/nubia-settings/stage.py \
  "$ANDROID/packages/apps/Settings" \
  "$ANDROID/device/nubia/sm8650-common/parts" \
  "$work/Settings"
diff -ru --exclude=.git "$ANDROID/packages/apps/Settings" "$work/Settings"
```

A diff exit code of 1 means files differ. Review the changes before copying the staged src and res directories into packages/apps/Settings in the disposable checkout. Keep the staged copy outside the Android tree to avoid duplicate modules. The script checks manifest targets and layout anchors, then copies icons from NubiaParts. Stop and review any upstream mismatch.

After selecting your normal tiro build target in the Android build environment, run `m Settings`. Integrate through your own ROM signing process. An app update requires the matching platform certificate and compatible manifest. Never share private platform keys.

## Verify

Check both controls open and that navigation leaves the fan and trigger values unchanged. Search for fan and trigger separately. On a same-version update the existing Settings Intelligence index returned no results for fan. The Nubia controls later became searchable without clearing app data. Individual query terms still need separate checks. Fan Control and the trigger switch both worked. Use [Trigger Check](../trigger-check/) to assess event delivery. Discard the disposable checkout to undo source changes.

The optional **Trigger mappings** row opens the separately installed [Nubia Trigger Mapper](../trigger-mapper/). The dashboard checks for its explicit activity when resumed. This shortcut grants no accessibility capabilities.
