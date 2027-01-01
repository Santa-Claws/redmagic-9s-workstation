# Offline framework hidden-API rewrite

This stage consumes the [complete framework implementation](play-services-boot.md) and [six-file D8 replay](play-services-boot-dex.md) of the disabled source candidate. It leaves both inputs untouched. No device, signing keys, API exemptions or policy edits are involved.

## Run

Use the same unprivileged account and read-only frozen checkout. Supply the private run directories printed by the previous two stages. Keep 6 GiB of disk and 8 GiB of memory available. The two passes run sequentially, using about 405 MiB of scratch per pass. Only the completed candidate JAR and flags CSV remain under a new private directory in `companion-lab/services-boot-hidden`.

```sh
python3 -IBu scripts/play-merge/services-boot-hidden/test.py "$OWNER_LAB" "$SERVICES_BOOT_RUN" "$SERVICES_BOOT_DEX_RUN"
```

The script checks the pinned stock graph, tools, boot jars and policy inputs. It replays the hiddenapi list and flag generation edges, changing only the framework implementation in the boot input set on the second pass. The generator uses the stock annotation CSV. The script independently reruns class2nonsdklist with the new stub flags and nine class JARs, including the corresponding implementation. Any difference in that CSV stops the run before encoding.

The stock hiddenapi tool encodes all six DEX files with the resulting policy. soong_zip, merge_zips and zipalign rebuild the final framework archive. A second parser reads class data and the ART hidden-API section of each final DEX and compares the flags on every defined field and method against the CSV. Its flag interpretation is specific to these pinned ART sources and DEX inputs.

## Findings

Stock stub flags, annotations, policy, unaligned JAR and aligned JAR reproduced byte for byte. The parser verified 465,765 stock members and 467,093 candidate members. Every retained member kept its stock labels. The only removed ID was the blocked no-argument constructor of `ActivityManager$$ExternalSyntheticLambda2`.

| Added member labels | Count |
| --- | ---: |
| blocked | 1,195 |
| blocked, test-api | 3 |
| public-api, sdk, system-api, test-api | 96 |
| core-platform-api, public-api, sdk, system-api, test-api | 26 |
| sdk, system-api, test-api | 9 |

All 1,329 additions appeared in the encoded DEX. The 134 additions carrying any label besides blocked are inherited method signatures. Their 62 declaring types are absent from the SDK 36 public JAR, though 44 carry the Java public access bit. The script checks the parent declarations and reports the two public broadcast receiver subclasses. A hidden class with inherited SDK methods still warrants a caller and component review. These labels alone establish neither an exported component nor runtime access.

The earlier partial no-location replay included 22 additional compiler artifacts absent from this complete compile, comprising 21 synthetic outer references and one compareTo bridge. The full compile has no additional IDs or changed labels relative to that partial set.

| SHA-256 | Artifact |
| --- | --- |
| `5b1b9a3f38f16bbc4d6fbd51fc4f4415b4ed4838c4e3f774624df3fd042506c3` | Stock aligned encoded JAR |
| `4e4c66686ab1efdfdec93bbc973daa5e5d4f2a9f87bbc5989eff9872583618f0` | Candidate aligned encoded JAR |
| `e84c59bc8a773d6f6d6aaa0519e2b8e8e9a617ccd61cc07855640d53374c438a` | Candidate flags CSV |

The symbolic pass compared all 48 boot inputs. All 1,392 new field and method IDs resolved by descriptor, including references as well as declarations. No duplicate types or remaining references to the removed constructor were found. As a separate negative control, the parser rejected the candidate against the stale stock policy because the added IDs were missing.

This host replay uses the existing graph and unchanged sibling modules. It does not establish a fresh Soong build, complete access or bytecode verification, dexpreopt success, bootability, or app behavior. Keep the feature disabled.
