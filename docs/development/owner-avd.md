# Stock Android 16 permission choices in one Owner

We used the three [code-free trial packages](owner-trial.md) in an isolated, offline AOSP SDK 36 x86_64 emulator, default image revision 2, build `BE2A.250530.026.D1`. Stock App info opened in `com.android.settings/.spa.SpaActivity`. The only photo was a generated blue and yellow rectangle. No accounts or personal contacts were present. This exercise checks Android’s own UI and the resulting runtime permission bits. The RedMagic, LineageOS changes, custom App info rows and Instagram were outside this test.

## Observed results

Each fixture targets API 36. For **Contacts**, we chose **Allow**, checked the package, then chose **Don’t allow** and checked it again.

| Fixture | Read after Allow | Write after Allow | After denial |
| --- | --- | --- | --- |
| both | Granted | Granted | Both denied |
| read | Granted | Undeclared | Read denied |
| write | Undeclared | Granted | Write denied |

Granting Contacts on **both** also gave write permission. A user who only wants to share one contact should consider that consequence before enabling this group. The media permissions stayed denied during this step.

For **Photos and videos** on **both**, we recorded the three `READ_MEDIA_*` bits after each change. Contacts stayed denied.

| Choice | IMAGES | VIDEO | VISUAL_USER_SELECTED |
| --- | --- | --- | --- |
| Initial denial | No | No | No |
| Always allow all | Yes | Yes | Yes |
| Allow limited access, before selecting | No | No | Yes |
| Allow (1), then reopen review | No | No | Yes |
| Allow none, then reopen review | No | No | Yes |
| Don’t allow | No | No | No |

The selected bit alone cannot tell the user whether any pictures were chosen. It was even set alongside both broad grants. The button beside **Allow limited access** had the accessibility label **Settings**. It opened the selection editor, which remembered both the one-item and empty selections on reopening. Choosing limited access changed permissions immediately. Opening the editor was a separate action on this build. Code-free apps cannot test effective provider reads, writes or access through independent URI grants.

## Reproduce in a fresh disposable guest

Use only a dedicated offline test emulator with one Owner, no personal media or accounts, and fresh installs of the three individually verified fixtures. Here `avd` is a private guest-only command wrapper inside an isolated emulator setup. It must have no path to USB devices, a remote host or a host ADB server. The wrapper maps a temporary directory called `files` to `/files` in the isolation boundary. Skip the trial if these conditions are unavailable.

1. Generate the one synthetic picture with `python3 -IB scripts/privacy/owner-avd/marker.py "$stage/files/tiro-trial.png"`. Record its digest. From the private wrapper directory use the following commands. Stop if the guest path already exists.

```sh
./avd shell 'test ! -e /sdcard/Pictures/tiro-trial.png' &&
  ./avd push /files/tiro-trial.png /sdcard/Pictures/tiro-trial.png &&
  ./avd shell am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///sdcard/Pictures/tiro-trial.png
```

2. Set `variant` to `both`, `read` or `write`. Open App info with the first command, confirm the trial label and use **Permissions**. Repeat the second command after each choice in the tables. A missing expected bit is inconclusive. Do not treat it as a denial.

```sh
pkg=org.redmagicworkstation.ownertrial.$variant
./avd shell am start -W -a android.settings.APPLICATION_DETAILS_SETTINGS -d "package:$pkg"
./avd shell dumpsys package "$pkg" | sed -nE 's/^ *android.permission\.([A-Z_]+): granted=([a-z]+).*/\1=\2/p'
```

3. For the media steps, stop if review shows anything except the single marker. Use the action beside the limited option to review. Toggle the item and confirm with **Allow (1)**, reopen and verify, deselect it and confirm with **Allow none**, reopen and verify, then go back and choose **Don’t allow**. Avoid tap coordinates across devices or builds.
4. Confirm every declared bit on all three packages reads false. Return Home and discard the disposable guest. For a continuing lab session, remove only the generated marker after verifying its exact path and digest and request a media rescan of that path.

In the measured run we verified the final denials, removed the matching marker, requested the rescan and confirmed Launcher was foreground. The guest remained available for further tests.
