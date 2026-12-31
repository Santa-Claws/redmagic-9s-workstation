# Arch Linux ARM package staging

For Tiro Desktop PRoot use the [separate desktop rehearsal](desktop.md). The rest of this page targets the Arch chroot.

Run on an unprivileged Arch Linux x86_64 host with Python 3.11+, Pacman, curl, bsdtar, GnuPG and Bubblewrap. These tools have no device transport. Keep the private staging directory outside Git.

Use the local Pacman database and dearmored Arch Linux ARM keyring from the [verified base](../arch-base/). The pinned keyring digest belongs to that snapshot. Do not replace it with a key from the download mirror. Set LOCAL to the extracted var/lib/pacman/local directory, RING to the binary keyring and WORK to a private working directory. Use a fresh sync directory for each review.

```bash
umask 077
mkdir -p "$WORK/sync"
for repo in core extra alarm aur; do
    curl -qfsS --proto '=https' --max-time 60 --max-filesize 30000000 \
        "https://mirror.math.princeton.edu/pub/archlinuxarm/aarch64/$repo/$repo.db" \
        -o "$WORK/sync/$repo.db" || exit 1
done
python3 -B stage.py "$LOCAL" "$RING" "$WORK" --fetch
bash rehearse.sh "$LOCAL" "$RING" "$WORK"
```

The databases are unsigned. They inform the solver and cannot establish freshness. The solver uses a copy with linux-aarch64 and linux-firmware packages omitted and checks dependencies before and after omission. The downloader accepts only fixed mirror paths, bounds sizes, checks SHA-256, requires the Arch Linux ARM build signature and compares the signed name, version and architecture. Only use a manifest after a successful run. A failed run may leave a previous manifest and partial cache. Re-run without --fetch to verify the local cache. Run `python3 -B -m unittest` here for input validation tests.

The rehearsal rechecks the cache, starts an isolated network namespace with the source database and packages read-only, and uses temporary Pacman and GPG state. It simulates package removal and upgrade with database-only transactions, verifies dependencies and compares the restored inventory with the original. This cannot test filesystem rollback, package hooks or runtime behavior.

## Device deployment boundary

Keep the current installation and home intact. Build a separate candidate, verify all privileged file modes, capabilities, account locks and generated caches, and test an isolated scratch home under the same non-root UID. Keep the original launcher path available. Treat candidate deployment, temporary elevated access, switching the launcher and retiring any installation as separate decisions. Never restore an old package database over newer files as a rollback.

## Optional host candidate

With the reviewed base and exact package manifest, a fourth argument to the rehearsal builds a separate, experimental filesystem in temporary storage. Allow several GiB of free memory. The output archive stays in WORK. Use a new private directory for the helper build.

```bash
bash rehearse.sh "$LOCAL" "$RING" "$WORK" "$BASE_ARCHIVE"
bash check-candidate.sh "$CANDIDATE_ARCHIVE" "$NEW_HELPER_DIR"
```

Set CANDIDATE_ARCHIVE to the file produced by the previous command. Only use a locally reviewed build. The filename digest checks consistency, not provenance. The helper pins that digest and size at build time, uses /data/local/tiro-arch-trial and refuses an existing directory. Its fixed write/read checks use a fresh home. It provides no mechanism to switch the installed terminal.

The optional build uses the host Pacman in a disposable user namespace with no external networking. It masks automatic hooks, skips scriptlets, and holds the ARM64 ldconfig binary aside until the transaction finishes. No ARM64 code is needed on the host. The exporter strips privileged file bits and excludes extended attributes. The extractor additionally restricts permissions, locks password entries and creates the test user. Never unpack the intermediate archive directly as a running system.

The reviewed run used 84,646,368 package bytes. There were 152 packages after the transaction. Extraction processed 37,313 entries. No setuid/setgid regular files or file capabilities were found in the archive. User namespace restrictions affected privileged ownership and capabilities for D-Bus, user mapping and terminal utilities. Two TPM configuration updates remained as .pacnew files. Automatic trust store regeneration, linker caches, package hooks, services and privileged utilities are unvalidated. This candidate is for isolated non-root smoke testing only.

## On-device trial

The test phone extracted the reviewed image to /data/local/tiro-arch-trial alongside the original guest. It used 777 MiB on device. Two independent offline sessions reported aarch64 and UID 65532. Pacman reported Bash 5.3.20-1, Pacman 7.1.0.r9.g54d9411-4 and glibc 2.43+r22+g8362e8ce10b2-2. The second session read and removed the first session's marker. Temporary staging was removed. SELinux stayed enforcing and Android Shell was denied root after revocation. These checks cover startup and persistence only.

## Vulkan preflight on the host

The trial Pacman database resolved 18 packages (8,479,084 bytes) for vulkan-tools and vulkan-freedreno. Each Arch Linux ARM package and signature passed stage.py verification. The full Hyprland, Kitty, Mesa, Vulkan tools, PipeWire, WirePlumber and Xwayland plan resolved 137 packages (174.5 MiB download estimate). The full plan was not installed.

[check-graphics.py](check-graphics.py) inspects the exact test archives with readelf. Its three positional inputs are the candidate archive, ordered Vulkan SHA-256 manifest and directory of package/signature pairs. It reads the archives as data. Supply the optional --turnip path to compare the vulkan-freedreno package from the [Trierarch 0.6.1 release](https://github.com/Beauty114514/trierarch-app/releases/tag/v0.6.1). The upstream archive and inner package checksums matched. The third-party package lacks an Arch signature.

The Arch package set resolved all scanned ELF dependency names. Only the Trierarch Turnip library contained the literal KGSL device path. That observation alone cannot determine runtime support. The third-party driver expects libdisplay-info.so.3, while Arch provides .so.4. Supplying --compat with the [Ubuntu ARM64 libdisplay-info3 package](https://packages.ubuntu.com/resolute/arm64/libdisplay-info3) resolved the missing name in memory. We verified the Ubuntu archive signature, index digest and package digest. Its exported symbols cover all 13 display-info imports observed in the driver. Never alias one ABI version to the other.

These are static checks limited to library names and ELF architecture. They do not prove runtime symbol resolution, device access, rendering, speed or stability. The original terminal and trial shell expose no GPU device. Keep the two Mesa builds separate. The stock Trierarch chroot sample runs the desktop as root and binds broad Android paths, so it is unsuitable for this non-root guest as written.
