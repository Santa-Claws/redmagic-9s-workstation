# Game Space switch

On LineageOS, use [Tiro Desktop](../../modules/desktop-host/) with [Nubia Trigger Mapper](../../modules/trigger-mapper/). Choose **Tiro Desktop** under **Game Space switch** on the unlocked phone. This mode runs through the existing accessibility service without a USB host or timer. Disable the other controllers before testing.

## Earlier USB prototype

The original Python controller requires a USB host. See the separate temporary phone trial below. No root, boot service, persistent network listener or changes to stock Game Space. Only an authorized, unlocked NX769J should be used. The computer's controller stays in the foreground. The switch still reaches Nubia software and may start Game Space.

## Components

- scripts/slider/install.sh copies the Trierarch rm9s configuration to slider, using the same guest storage and PipeWire settings. The launcher runs session.sh around the prebuilt profile command. The original profiles remain available.
- scripts/slider/control.py uses getevent on the identified gpio-keys_nubia device over USB. The state mapping in configs/hardware/slider.conf accepts workstation, android or ignore. It waits for changes and does not assume an initial position.
- The internal Trierarch shell runs bridge.sh in the foreground. A temporary localhost connection on port 36743 over ADB reverse carries only fixed mode commands. No received strings are executed as shell code. Do not start the bridge with a manually chosen port or leave it connected to an untrusted computer.
- OFF requests an idle exit through a private FIFO. The guest checks Hyprland clients twice, 120 ms apart. Active clients, errors or unknown replies prevent the helper from requesting an exit. Android may still kill the app. Empty window lists cannot protect background jobs or a window created just after the final check. Save work before testing. No force-stop fallback.
- ON should open or resume the desktop. OFF should return to Android. A preserved desktop still uses resources. This prototype is for testing with an otherwise idle lab, not unattended daily use.

## Physical test, 2026-12-25

Moving the switch ON brought up Hyprland. OFF with no open windows ended Hyprland and returned to the stock launcher. ADB observed both transitions. The stock launcher was already in front before the controller attempted Home. No stock features were disabled.

**Save work and close desktop windows before OFF.** In the first simulated OFF test Android killed the original Trierarch process after the controller sent Home. The Android exit record cites excessive child CPU use. Kitty also ended. The revised controller now withholds Home until Hyprland exits. A simulated OFF and ON preserved the same test Kitty and compositor processes. A simulated OFF after closing Kitty then ended Hyprland. The stock slider can independently change focus, so this does not guarantee physical OFF will protect open windows. Background jobs are not covered.

## Operation

With USB authorized, the phone unlocked, the slider OFF and Trierarch closed, the host shortcut is `./scripts/slider/control.py --launch`. It launches the app, waits for the activity and types the bridge command. Leave the phone untouched while it starts. The shortcut refuses to type into an already running app. Wait for the listening message, then switch ON. The --launch shortcut passed mocked ADB tests. The live hardware test used --arm with manual mode followed by live. Keep the host command running. Use Ctrl+C to disconnect after returning to Android.

The alternative for an already open app is `./scripts/slider/control.py --arm` at the clean internal shell. In manual test mode, enter `live` to begin listening for physical events on the same connection.

From the existing Trierarch internal shell, after verifying no running session, leave the prompt empty. Run `scripts/slider/control.py` on the host and enter the printed command in that shell. Optional --arm types that command over ADB. Use --arm only while looking at a clean Trierarch internal shell prompt. The activity name alone cannot distinguish the desktop from the terminal. Optional --manual accepts 1 and 0 from host stdin to simulate the two states without moving the switch.

Ctrl+C stops the host listener. It does not close the desktop. USB disconnection also ends control. Before retrying after an interruption, check the prompt and existing sessions. If a reverse mapping remains, remove only the controller's specific port. For manual exit use the [tested desktop procedure](trierarch.md), with the profile name slider.

## Deployment and rollback

On this phone the installed files are under the app's private files directory. For a fresh install after creating rm9s, verify the three shell files against the local project, place them in rm9s-usb/ and run `sh rm9s-usb/install.sh` in the internal shell. Keep guest data private. To retire this prototype, first end all sessions. Remove only config/profiles/slider.toml, rm9s-usb/, slider.tgz, rootfs/trierarch-arch/root/rm9s-session.sh and the FIFO rootfs/trierarch-arch/tmp/rm9s-mode. Keep the shared Arch tree and the original rm9s profile.

## Reconnection

When the controller is interrupted, return to the original Trierarch shell via the floating terminal button. Check `trierarch status slider`. With the slider profile running and no bridge command active, add `--attach` to the host command. The generated command checks for the running slider profile before opening the connection. Do not use --arm from another app, a guest desktop or a shell containing any partial command.

Host ADB aborted twice on reverse connections with dynamically selected ports. The controller now requests port 36743 explicitly and refuses to rebind an existing mapping. After a failed session inspect `adb -d reverse --list`. Only remove a stale mapping known to belong to this controller. The earlier port choice is a suspected factor, not an established cause.

## Temporary phone trial

From the repository run `python -B scripts/slider/portable.py --arm` only after confirming the slider is OFF, the phone is unlocked and the foreground Trierarch internal prompt is empty. Requires the installed slider profile and bridge, authorized USB, Python and Go. Test the ARM64 event decoder with `go test scripts/slider/portable/*.go`.

This cross-compiles local Go source and starts a temporary ADB shell process under /data/local/tmp/rm9s-trial. It inherits shell privileges, reads only the dedicated switch and uses the host mapping. It accepts one local HTTP connection on a random loopback port, then closes the listener. Local apps could race the initial connection. No incoming commands are executed. The existing bridge accepts only four fixed verbs. No ADB reverse, root, installation or boot hooks. Keep work saved because stock Game Space can still take focus.

After arming, unplug and try ON, wait for the empty desktop and then OFF. Reconnect and check `adb -d shell cat /data/local/tmp/rm9s-trial/status` before expiry. The first trial uses a 15-minute process timer. To end early use Ctrl+C in the idle internal terminal running the bridge after the desktop has exited. Expiry stops switch handling without terminating Hyprland. The shell wrapper removes the binary and status on normal exit. A reboot or abrupt kill could leave these two inert files behind. Verify no trial runs before clearing any leftovers. USB is required to arm again.

## LineageOS 23.2, December 27

On this kernel ON sends KEY_RED and OFF sends KEY_GREEN. Handle DOWN only, ignoring releases and repeats. The USB controller, Go decoder and preview also retain the stock SW_PEN_INSERTED path. The Go decoder passed replay tests only on this build.

Run `python -B scripts/slider/demo.py` for one temporary USB cycle on an unlocked, awake device starting at Home with slider OFF. ON opens the exported Fan Settings activity. OFF sends Home only with that activity focused. Leave the UI alone during the test. Exits after a cycle or 150 seconds. Fan Settings opened and the host confirmed both transitions and the launcher on return. Fan setting remained off. No resident controller or automatic action remains after exit. The full Linux environment needs reinstalling before retesting workstation mode.

## Phone-only trial on LineageOS

Start with the reviewed slider profile installed, no active desktop, no USB controller and an empty Trierarch internal terminal in the original files directory. Keep the phone awake and unlocked. Use `python3 -B scripts/slider/portable.py --arm --rehearse` on the host to run one automated round trip from Home. It requests exit after ten seconds. Verify the launcher is visible and the desktop processes are gone.

For physical controls, use `python3 -B scripts/slider/portable.py --arm` from the same starting conditions. After the armed message, return to Android Home and unplug USB. The temporary Android Shell process reads only the dedicated slider input node and uses a loopback connection to the app. It expires after 15 minutes. Expiry disconnects control and leaves running desktop windows alone. No root or boot service is required.

A request to open the Android activity may complete before it has focus. The controller now waits for focus and checks the screen lock again before sending a desktop request. Startup timeouts leave the listener available for another OFF/ON cycle. While armed, inspect `/data/local/tmp/rm9s-trial/status` over USB for switch and launch stages. The trial removes its status and executable on exit. A terminal prompt alone does not confirm a running desktop.

The updated listener passed one physical unplugged cycle on LineageOS 23.2. The owner saw Hyprland and then Android Home. After USB reconnection, the status showed ON, focus on attempt one, a start request, desktop active, OFF and Home. Android launcher focus and Hyprland exit were independently checked. The original failure was not reproduced, so the timing hypothesis remains unconfirmed. Long-term reliability and startup after reboot have not been validated.

### Timing on LineageOS

The LineageOS path skips the 1.2 s delay previously reserved for the stock game launcher. On the phone, status checks run only during transitions, every 100 ms plus command time. Both idle checks are retained with 120 ms between them. Existing guest profiles need the current session.sh installed as /root/rm9s-session.sh while the desktop is stopped.

Two simulated starts from Home on the test device detected the Hyprland process at 1,854 and 1,866 ms from the ON request. One timed OFF request reached the Home command in 890 ms. These are process and command timings. They exclude initial controller setup and do not measure the first interactive frame. The listener blocks on input between transitions.
