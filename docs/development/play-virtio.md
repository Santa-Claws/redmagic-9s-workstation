# Disposable LineageOS 23.2 VirtIO preflight

The [LineageOS QEMU guide](https://lineageos.github.io/lineage_wiki/libvirt-qemu.html) documents a community-maintained PC target with no official images or OTA. Its [product makefile](https://github.com/LineageOS/android_device_virt_virtio_x86_64/blob/9de894dfb1bca01566bc15f11823fe57112276c6/lineage_virtio_x86_64.mk) selects 64-bit x86, Wi-Fi-only tablet defaults and no phone hardware. The [lunch choices](https://github.com/LineageOS/android_device_virt_virtio_x86_64/blob/9de894dfb1bca01566bc15f11823fe57112276c6/AndroidProducts.mk) include userdebug. The proposed combination is `lineage_virtio_x86_64-bp4a-userdebug`. Build selection, boot and Android process startup remain untested. A successful guest could exercise package lookup, Binder and AMS attachment without validating RedMagic hardware.

## Offline inventory and space

From the repository root, supply a frozen source directory, an existing private writable directory on the prospective build filesystem and the retained stock tiro OUT_DIR. No files are staged. The scripts make no network requests.

```sh
v=scripts/play-merge/virtio-preflight
python3 -IB "$v/test.py"
python3 -IB "$v/check.py" plan "$FROZEN" "$WORKSPACE" --reference-out "$STOCK_OUT"
```

The plan checks five frozen file hashes covering the release, Lineage version and inherited base products. It rejects any collision or symlink in the 14 planned destination paths. This is a pre-staging check specific to this snapshot. It does not authenticate the full frozen tree.

The guide's 400 GB figure covers a whole workspace. The incremental estimate assumes read-only reuse of existing sources and one new isolated output. GNU du counts allocated bytes on one filesystem for the reference out, including its unrelated artifacts. Free space already excludes that retained output. The measured proxy was 115,936,342,016 bytes against 8,165,470,208 available, a shortfall of about 100.4 GiB before staging. The true peak for this target is unknown. Compression, quota, inodes and concurrent writers can affect capacity.

Use `--output-bytes N` instead of `--reference-out` for an independent output estimate. Add all three nonnegative byte estimates on that same filesystem for a complete budget.

* `--dependency-bytes` includes new checkout data, Git metadata and any LFS content.
* `--scratch-bytes` includes temporary files, writable source copies if required, retained images and any second output.
* `--reserve-bytes` keeps the operator's desired free space available.

Exit 2 means SHORT against the supplied estimate or UNKNOWN with incomplete inputs. Exit 1 rejects inconsistent data or environment. Exit 0 from plan means only that the supplied budget fits. It grants no build approval. The source projects remain missing even when space fits.

## Provenance replay

The lock records 14 exact branch commits and root trees. The six dependency manifests link the [device](https://github.com/LineageOS/android_device_virt_virtio_x86_64/blob/9de894dfb1bca01566bc15f11823fe57112276c6/lineage.dependencies), [VirtIO common](https://github.com/LineageOS/android_device_virt_virtio-common/blob/f17927b21dd5eceaf85c8dd3f3e7f8e1a7d3d074/lineage.dependencies), [virtual hardware](https://github.com/LineageOS/android_device_virt_virt-common/blob/00c9589ac97793bc7a023c6db88e704c191c8f24/lineage.dependencies), [mainline](https://github.com/LineageOS/android_device_mainline_common/blob/5c5fd330f4cc0d7214eca65032b03c252b008f82/lineage.dependencies), [Mesa](https://github.com/LineageOS/android_external_mesa/blob/5a6bb76986d2d111599baf18e1dcd20b5ffd02c4/lineage.dependencies) and [DRM composer](https://github.com/LineageOS/android_external_drm_hwcomposer-upstream/blob/8976786556df09c42b4ad41dd93969c6792f324d/lineage.dependencies) projects. Both Mesa references converge. Eight root listings contain no dependency file.

To repeat the online metadata collection on a trusted network, use a fresh private directory. These 50 small HTTPS responses include commit metadata and should remain private. No credentials are needed. Review URL output first. Stop on errors or branch movement and review changes separately.

```sh
(
  set -eu
  umask 077
  cache=$(mktemp -d)
  python3 -IB "$v/check.py" urls > "$cache/urls"
  while read -r name url; do
    curl -q -fsS --proto '=https' --max-time 30 --max-filesize 262144 \
      -o "$cache/$name" "$url"
  done < "$cache/urls"
  python3 -IB "$v/check.py" verify "$cache"
  python3 -IB "$v/test.py" "$cache"
)
```

Verification checks captured branch refs against the lock, reconstructs Git root tree IDs and checks product and dependency file blob IDs, SHA-256 and recursive mappings. GitHub reported zero verified commit signatures in this sample. This establishes consistency with retrieved public metadata only. A supplied cache cannot independently authenticate GitHub, source bytes, firmware licensing or artifact signatures. All three test groups passed including five altered-input controls.

## Future staging boundary

1. Use the printed dependency-first order in a separate source view. Review the exact commits, firmware redistribution and usage terms, boot manager and Mesa prebuilts before acquisition. Check out each reviewed tree only at its printed path, with no branch fallback. Verify actual Git trees, LFS objects and any submodules separately. Keep the frozen lower layer and phone outputs immutable.
2. Check the guide's Mesa prerequisites in the isolated builder. Meson, glslangValidator and the Mako module were discoverable on the inspected host. Host discovery does not establish version compatibility. Validate module discovery offline before a full build. The dependency list covers Lineage manifests only.
3. Compare stock first and then the disabled platform overlay with the same device sources. Use fresh guest state, no host shares, USB passthrough or network, and require enforcing SELinux. Keep runtime tests synthetic and permission-free. No guest, download of build inputs, signing or platform change is part of the preflight.
