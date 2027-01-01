# Phone development setup

See the [desktop package rehearsal](../../scripts/linux/arch-stage/desktop.md) before changing the PRoot base. To compare it without installing packages, transfer `basecheck` using the helper below. In the internal Android shell run `(set -C; cat basecheck > rootfs/trierarch-arch/root/basecheck)`, then run `bash basecheck` from the guest home in Kitty. This checks the package inventory and six selected files. A match alone cannot establish upgrade safety.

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

On one RedMagic 9S Pro the test reported aarch64, Git 2.56.1, Python 3.14.10, aarch64-unknown-linux-gnu and DEV_CHECK_OK. A separate Nano 9.3 file survived idle shutdown and executed in Python after relaunch. DNS and an HTTPS HEAD request to archlinuxarm.org returned successfully. The original image lacked ssh, Neovim, Node, npm and Fish on PATH. See the Firefox warning below before browsing.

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

## Optional development bundles

These overlays target the same guest snapshot as the compiler links above. Use those links first. Each bundle lives under /opt/tiro-GROUP with relative links in /usr/local/bin. Bash remains the default. Updates are manual. Pacman does not track these files.

| Group | Kitty check | Tested on the phone after relaunch |
| --- | --- | --- |
| tools | `toolscheck` | Fish 4.10.0 performed arithmetic and Neovim 0.13.0 wrote a Python program that printed 42. Interactive editing and shell input also passed with `nvim` and `fish`. |
| build | `buildcheck` | Node 24.22.3 arm64 generated C++ source. CMake 4.5.2 built it and CTest passed 1/1. |
| npm (requires build) | `npmcheck` | npm 12.2.3 installed a local dependency offline with scripts disabled. Node imported it and npm created a lockfile. Registry access, npx execution and native addons remain untested. |

**Known issue.** On this image `pacman -Dk` reports that extra-cmake-modules lacks cmake. The original /usr/bin/cmake also lacked librhash.so.1. The build overlay takes precedence on PATH and supplies private libraries for its commands. It leaves the original database and binary untouched. Check the database separately before considering upgrades. A passing build test does not establish that package upgrades are safe.

### Reproduce or remove

Follow the Transfer section above. Set AUDIT on the computer to your [Arch ARM audit directory](../../scripts/linux/arch-stage/) with the pinned keyring.gpg. From configs/tiro-desktop, transfer `python3 stage.py bundles.sh` once. For each group in table order, run on the computer, substituting the group name for tools as needed

```sh
python3 tools.py "$AUDIT" --group tools --fetch
python3 stage.py tools.tar --audit "$AUDIT"
```

The first command verifies pinned package metadata, digests and detached signatures and prints the bundle SHA-256. Omit --fetch for an existing cache. Mirror snapshots can expire. The second command rebuilds from verified cache and prints the transfer command. Use only archives produced by this reviewed checkout. The shell installer trusts the digest you supply. It cannot authenticate the source on its own.

Paste the transfer command in the internal Android shell and wait for OK. Verify the slider session is stopped. Run `sh bundles.sh tools apply DIGEST` with the full computer-generated digest, then `sh bundles.sh tools check`. After success remove the transfer copy with `unlink tools.tar`. If interrupted, inspect the destination and links before retrying. Extraction and linking are separate steps. Launch Kitty to run the checks in the table.

To undo, stop the guest and run `sh bundles.sh npm restore`, then repeat for build and tools as applicable. Restore checks link ownership by target, unlinks the commands and retains the files in the printed disabled directory. It refuses changed links. Host fixture tests are in tests/test_tiro_bundles.py.

## Browser and package diagnostics

**Avoid the stock guest Firefox launcher for browsing.** On the tested image, /etc/profile.d/99-trierarch-firefox.sh exports five Mozilla sandbox overrides and a shared memory override. The CONTENT, GMP, RDD, SOCKET_PROCESS and UTILITY sandbox variables reached Kitty. A fresh offline Firefox 161 profile with the sandbox overrides cleared showed a blank local page and repeated signal 11 child failures. Both Wayland and X11 failed. The X11 probe also cleared MOZ_SHM_NO_SEALS. No cause has been established. The first session ended with status 137 and a new compositor started. Save work before reproducing. Do not bypass the sandbox to address this.

Use the Transfer steps above for any of `preview`, `dbcheck` or `webcheck`. After checking the checksum, copy each new file from the internal Android shell to the guest home. For example

```sh
(set -eC
 f=rootfs/trierarch-arch/root/preview
 test ! -L "$f"
 cat preview > "$f"
 cmp preview "$f"
 unlink preview)
```

In Kitty, run `cd` first. To remove a helper, stop it and unlink its copy in the guest home.

- `bash dbcheck` copies the installed and cached repository databases to a temporary directory. It uses a minimal Pacman configuration with file-only sources and print-only resolution. It never syncs, downloads or installs. On one phone the copied database reported the existing missing dependency, zero names outside cached repositories and zero upgrade candidates against that cache. CMake resolved to cppdap, libuv, rhash and cmake. A current mirror can differ. Rehearse actual transactions only in a separate disposable guest with independent files and a tested restore path.
- `bash webcheck` and `bash webcheck x11` are failure reproducers for disposable sessions. Each uses a temporary profile and a local HTML test. Firefox offline mode does not isolate the network. The launcher times out after 90 seconds and attempts cleanup on shell exit. A session crash may leave a temporary profile under /tmp.

### Preview a local page in Android

If updating a previous copy, stop it first. Move the verified old helper to an unused backup name before following the Transfer steps above. The copy command refuses to overwrite files.

1. In Kitty run `cd` then `python preview` for the demo, or `python preview index.html` for a single trusted, non-sensitive page in your home directory.
2. Switch to a trusted Android browser. Type the entire printed address directly in its address bar, including `http://127.0.0.1`, the port, slash and 14 lowercase letters. Avoid search or link sharing. Opening Android links from Kitty hasn't been verified.
3. Press Back to return to Kitty. The helper exits after one accepted request or two minutes. Use **^C** to cancel early. Run it again for a fresh link to reload the page or retry after an interrupted response.

Other apps can reach loopback. The random path makes guessing difficult, but anyone with the link can fetch the snapshot first. Local apps can also stall the server. Terminal output and browser history may retain the address. The page policy allows inline CSS and JavaScript and restricts external requests. The helper serves one exact path, checks the Host header, rejects explicit cross-site requests and prefetch headers, refuses final symlinks and limits files to 1 MiB. It never lists directories.

From the repository root run `python3 -IB tests/test_tiro_preview.py` for in-memory HTTP and file tests. Jelly previously displayed the demo and handled input on LineageOS using the older port-only helper. The one-use version still needs a phone test.
