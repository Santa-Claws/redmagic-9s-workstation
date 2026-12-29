# Offline Arch Linux ARM base

This is a fixed-purpose installer and two-session persistence check for the tested rooted REDMAGIC 9S Pro. It does not provide an interactive launcher. It has no boot receiver, daemon, network listener, Android filesystem binds or root login. A chroot shares the host kernel and does not provide a strong security boundary.

## Build and review

Start with the generic AArch64 archive from [Arch Linux ARM](https://archlinuxarm.org/about/downloads). Check the publisher's detached signature independently against the official signing key. The helper accepts only the reviewed August 2026 archive. A newer download needs a fresh archive review and a new digest and size. Do not substitute files merely to make the check pass.

Use Go 1.25 or later on Linux. Set TIRO_ARCHIVE to the absolute path to the verified archive, then run these commands in this directory. The full extraction test uses about 3 GiB of temporary space. Without TIRO_ARCHIVE it skips the archive test.

```sh
go test -v *.go
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go vet *.go
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o helper main.go extract.go
```

The installer expects arch.tar.gz next to the helper. Review both artifacts and their checksums before any privileged execution. Use a trusted USB host and ensure no other debugging clients are connected. A Magisk grant to Android Shell permits root for authorized debugging clients. Keep that window short and revoke the grant immediately afterward.

## Operations

- **install** creates /data/local/tiro-arch with mode 0700 and refuses to replace an existing directory. It hashes a private temporary copy before parsing. The initial tree deliberately uses root ownership, strips set-ID bits and file capabilities, and creates symlinks last. Archive owners, extended attributes and timestamps are not restored. All password hashes are locked. Services expecting package-specific ownership may need additional setup. The build does not start systemd.
- **write** enters rootfs as tiro, UID and GID 65532, in a new network namespace with no supplementary groups and no-new-privileges. The test checks account, platform, package inventory, home and system write permissions, then creates a marker with no-clobber.
- **read** launches a new process under the same constraints and requires the saved marker before removing it. The test exercises home persistence across sessions. It does not prove persistence across a factory reset.

Each test runs a fixed command with a timeout. No guest root shell or arbitrary command interface is provided. Remove only the verified staging files after the test. To retire the installation, first preserve needed guest files, verify that no processes or mounts are using the exact directory, then remove the dedicated installation with owner approval. Removing a launcher alone will not remove the filesystem.

## Observed on LineageOS 23.2

The host rehearsal and phone install each processed 49,104 entries. Both sessions reported aarch64, UID 65532, Bash 5.3.15 and glibc 2.43. Pacman 7.1 queried its local database. The marker survived across processes. The phone remained SELinux enforcing. Temporary Shell superuser access was revoked and a subsequent root request was denied.

Desktop launch, online package installation, hardware graphics and sound remain untested in this base. Keep package signatures enabled. Review the inherited mirror configuration and keyring before any networked update. Do not point a generic privileged desktop launcher at this guest without reviewing its mounts and credential handling.
