# Expanded VPN status and Tailscale text

The two local preference types expand titles and summaries after normal binding. AndroidX uses the class name as part of the view type. Keeping each distinct isolates their layout changes from ordinary rows. Tailscale still inherits RestrictedPreference. Neither class changes policy, traffic or permissions.

## Build and compare

Use the Tailscale-enabled [default network](../default-network/) overlay as input. Layer the output above the existing staged sources in a private build. Include both new Java files in the Settings target. Keep the previous unsigned APK for comparison and the trusted installed APK separately for rollback.

```sh
p=scripts/privacy/settings-wrap
python3 -IB "$p/stage.py" "$NETWORK_SETTINGS" "$NEW_OUTPUT"
# Build the combined Settings target in a disposable copy, then align the APK.
python3 -IB "$p/verify_apk.py" "$ROUTING_APK" "$PREVIOUS_APK" "$EXPANDED_APK" --tools "$HOST_BIN"
```

The unsigned aligned test build had SHA-256 `1a332aaf151a7443e13f5ab0f9a40635a29429c205d95496290d23d8e0f6e674`. The comparison found two additional classes and two corresponding XML type changes. All 45 default strings from the three overlays matched the compiled values. The inspected manifest, resource names, other checked layouts and ZIP entry names matched the preceding APK. This inventory cannot verify every instruction, translations or signer identity. The disabled Require VPN experiment remains outside this build.

## Offline checks

Run with Pillow, a frozen Lineage Android 16 checkout and the [offline Android host cache](../../android-lab/README.md). Use an empty private scratch directory outside the checkout.

```sh
python3 -IB scripts/privacy/settings-wrap/test.py "$FROZEN" "$HOST_DEPS" "$SCRATCH"
TMPDIR="$SCRATCH" python3 -IB scripts/privacy/tailscale-link/test.py "$FROZEN"
TMPDIR="$SCRATCH" python3 -IB scripts/privacy/default-network/test.py "$FROZEN"
```

The first command reads the English shortcut and route XML and checks SettingsLib's traditional and expressive limits in `SettingsTheme/res/layout-v33/settingslib_preference_frame.xml` and `values-v36/styles_preference_expressive.xml`. Both cap titles at two lines and summaries at ten. The API 36 tests verify nonlinear sizes for the expressive 14sp and 16sp text and exercise explicit line breaks in a standalone TextView. An eleventh summary line left the measured height unchanged despite the full text surviving in getText(). The short replacement measured correctly. Removing the cap let the longer text grow.

The table is a **risk estimate** using frozen RobotoStatic Regular and greedy English word breaks. Width means usable text space after icons and padding. Each asterisk flags a stock line budget overrun. Routes use specific prefixes with partial coverage in both families. Direct and limited append the respective policy hints. Mixed adds throw and unreachable routes to both families. At 208dp and 200% font size the original four-part Tailscale guidance estimated 14 lines, Direct 18 and mixed Direct 22. Even at 100% Direct estimated 11 lines. All sampled titles fit. A narrow window can therefore hide the last warning even at default scale.

The first check also stages the actual overlays, rejects incomplete and conflicting inputs and runs both Java overrides against lightweight AndroidX and restricted-preference stand-ins with Android 16 TextViews. In two bind cycles the eleventh line increased measured height and the simulated admin text survived. Missing or non-text children caused no exception. Real AndroidX recycling and real admin state still need device checks.

The other commands replay shortcut visibility, destination validation, reuse, registration, handoffs, policy changes and late callbacks using host fixtures. No stale state surfaced there. Recheck on resume and after uninstalling or disabling the client while Settings remains visible. The shortcut revalidates on tap, so an already visible stale link may persist until tapped or rebound.

Robolectric legacy graphics cannot verify Android font shaping, hyphenation, exact measurement of real wraps, theme overlays, scrolling or TalkBack. On a test device check 100%, 150% and 200% with a narrow screen. Scroll both rows off and back, confirm the final warning remains readable and that TalkBack reads it. Only the shortcut should open the client. Return to the page and verify the current network summary replaces any old one. These checks require no policy changes.
