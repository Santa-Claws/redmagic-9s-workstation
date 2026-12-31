# Phone development setup

These optional helpers target the Tiro Desktop fork of Trierarch 0.6.1 with its own Arch PRoot guest. They require no Magisk grant. The guest's root prompt represents simulated privileges. Keep personal data and credentials out of this environment.

## Transfer

Review the files first. Start with the app's internal Android shell in its home directory. The Arch menu terminal button opens this shell. Save work, close guest windows and verify that `trierarch status slider` shows stopped before applying or restoring settings. If the guest is still running, use the mapper's Request idle exit and return to the shell. Avoid restarting the desktop in between.

On a computer with one authorized USB phone attached, run `python3 configs/tiro-desktop/stage.py mobile.sh`. Paste the printed command into the internal shell within 90 seconds. Verify the filename and OK result. Repeat with `guest-links.sh` and `devcheck` as needed. The script offers only the selected file on a random loopback port and removes its ADB reverse mapping on exit. The command refuses existing regular files. Check any failed or partial transfer manually before retrying. The checksum verifies transfer against your local checkout.

## Apply only what you need

Run these separately in the internal Android shell. Replace apply with check to verify or restore to undo.

- `sh mobile.sh apply` centers the portrait clock and calendar in Noctalia's active state for 558 × 1240 logical pixels. It changes Kitty's font size from 13 to 15. Enable IME resize in the floating Arch menu to fit the desktop above the Android keyboard.
- `sh guest-links.sh compiler apply` adds relative gcc, g++, cc and c++ links in the guest's /usr/local/bin. This handles a specific prebuilt image whose compiler links point at the original app's private directory. The original links stay intact. Recheck after package upgrades. Other tools can have stale paths.
- `sh guest-links.sh clock apply` creates a missing /etc/localtime from the Android time zone using the guest zone database. This is a snapshot. Restore before changing zones. A different zone or changed link will block automatic removal.

Layout backups stay under the guest's ~/.config/tiro-mobile-v2 directory. Restore compares both files before replacing them, ignoring final newline differences in Noctalia and rounding widget coordinates to three decimal places. Review changes manually if either comparison fails. Backups remain after restore with a renamed directory. An interrupted multi-file update may require manual recovery.

## Develop and test

For the optional test copy, run `(set -C; cat devcheck > rootfs/trierarch-arch/root/devcheck)` in the internal shell. Launch Tiro Desktop, tap **>_** then **+T**, and run `cd` followed by `bash devcheck` in Kitty. It creates a temporary Git project, builds and runs C and C++ programs, exports the commit and repeats the build from the archive. Look for DEV_CHECK_OK. No network required.

On one RedMagic 9S Pro the test reported aarch64, Git 2.56.1, Python 3.14.10, aarch64-unknown-linux-gnu and DEV_CHECK_OK. A separate Nano 9.3 file survived idle shutdown and executed in Python after relaunch. DNS and an HTTPS HEAD request to archlinuxarm.org returned successfully. The standard ssh command, Neovim, Node, npm and Fish were absent from PATH. The guest package manager and browser still need independent testing.

Run `python3 tests/test_tiro_mobile.py` from the repository root for host fixture tests. These cover restoration, refusal of unrelated edits, changed links and unexpected geometry.

## Optional standalone SSH client

For the tested snapshot only, use the [Arch ARM package cache](../../scripts/linux/arch-stage/) with keyring.gpg and stage/packages under the same audit directory. Run `python3 configs/tiro-desktop/stage.py tiro-ssh --audit "$AUDIT"` on the computer. It checks the pinned keyring, package, detached signature, build signer and extracted client hash. Only the client binary is transferred. Paste the printed command at the internal Android shell home prompt and confirm the checksum. With the guest stopped and its standard directories intact, run in that shell

```sh
(set -eC
 f=rootfs/trierarch-arch/usr/local/bin/tiro-ssh
 test ! -L "$f"
 cat tiro-ssh > "$f"
 cmp tiro-ssh "$f"
 chmod 755 "$f"
 unlink tiro-ssh)
```

In Kitty, `tiro-ssh -V` reported OpenSSH 10.6p2 with OpenSSL 4.1.0. The offline check `tiro-ssh -G localhost | wc` returned 84 lines. No remote login was tested. No daemon, keys, global configuration or package hooks are installed. This standalone copy requires manual updates. Keep private keys out of the PRoot guest. To remove it, verify that the file still matches the client digest in stage.py, then run `unlink /usr/local/bin/tiro-ssh` in Kitty.
