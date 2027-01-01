# Rebuilding Android 16 with the compatibility logging changes

The [logging review](play-services-privacy.md) identified compatibility code that could print identifiers, intent contents, settings and exception details. This experiment carries the scoped changes through the actual framework build and Android Runtime (ART) tools. Startup remains disabled in both candidates. The phone and release artifacts are unchanged.

## Replay

Keep the [source overlay](play-services-source.md) and three existing control outputs from the disabled build before log removal. These are the directories from [framework Java](play-services-boot.md), [DEX](play-services-boot-dex.md) and [hidden API processing](play-services-boot-hidden.md), respectively. Use the private lab account and the same read-only source and build inputs. Reserve the space required by each stage, plus room for the accumulated outputs.

```sh
python3 -IBu scripts/play-merge/services-boot-private/test.py "$OWNER_LAB" \
  "$SOURCE_RUN" "$BOOT_CONTROL" "$DEX_CONTROL" "$HIDDEN_CONTROL"
```

The [driver](../../scripts/play-merge/services-boot-private/test.py) checks each control's path and digest. It generates a temporary redacted tree, rechecks the original and derivative inventories after compilation and runs the existing tools with separate expected hashes. Each stage still checks stock independently. The ordinary commands retain their previous output hashes. Keep all four printed result directories private.

## Measured differences

* The stock Java build produced 25,509 class files. The disabled build with logging changes produced 25,609. Compared with the previous disabled build, 34 class files changed and every packaged entry kept its name.
* Both disabled DEX builds defined the same 37,367 classes and matched on 1,440 other entries. The most crowded DEX still had 242 free method slots. Check capacity again with each addition.
* The encoded framework has 467,092 members. Of the 1,328 additions relative to stock, 1,194 have the exact flag `blocked`. Compared with the earlier disabled policy, all 744,884 retained lines matched in order. A single blocked compiler-generated getter for `GmcPrivSettingsHooks.TAG` disappeared along with its logging use. Six negative checks cover a missing or duplicate removal, changed flags, truncation, an extra entry and reordering.
* The [ART replay](play-services-boot-art.md) checked 64 boot outputs and four mainline outputs. All 62,840 original class statuses matched in each comparison. Of the 142 additional classes, four needed run-time verification in the split check. All 142 reached verified or initialized states in the combined check.

A boot test must still exercise real process startup, SELinux policy, package updates, failure recovery and interaction with the matching [system services](play-services-server-jar.md). These results do not establish those properties or prove that every log path is private.
