# Offline framework DEX replay

This check follows the [framework implementation replay](play-services-boot.md). It stops before the bootclasspath hidden-API rewrite. The package remains a private build intermediate. Nothing is signed, installed, enabled or passed to ART.

## Run

Use the same unprivileged account and read-only frozen tree. Pass the private directory printed by the implementation replay. Leave 7 GiB of disk and 12 GiB of RAM available for the host checks. The two D8 processes run sequentially with a 4 GiB Java heap each.

```sh
python3 -IBu scripts/play-merge/services-boot-dex/test.py "$OWNER_LAB" "$SERVICES_BOOT_RUN"
```

The script pins both complete input JARs, the Soong graph and rule, the compiler JAR, launcher, two ZIP tools and all 13 library inputs. It extracts the ordered library list and checks the module flags. It invokes the Android tree's Java D8Wrapper entry point directly with min API 36, platform mode, no DEX input and the graph's three rewriting and annotation properties. It uses local JVM resource limits and omits the shell crash handler. It packages uncompressed DEX with soong_zip, then merges the original resources with merge_zips while stripping class files.

The entire regenerated stock ZIP must equal the pre-hidden-API framework-minus-apex stock build. The candidate goes through the same pipeline. Only a successful candidate is retained under a new private directory in `companion-lab/services-boot-dex`. No Ninja commands run.

## Results

Both builds produced six DEX 039 files. Every input class descriptor survived, including all 100 additional compiled classes. The total went from 37,225 to 37,367 unique definitions, with the other 42 additions generated during DEX compilation. No stock descriptor disappeared. The 1,440 remaining entries including the manifest matched by name and uncompressed content.

| DEX | Stock method IDs | Candidate method IDs | Free method IDs | Candidate field IDs | Candidate type IDs | Candidate class definitions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 65,178 | 65,460 | 76 | 41,226 | 8,902 | 6,559 |
| 2 | 62,893 | 62,894 | 2,642 | 31,971 | 8,636 | 6,885 |
| 3 | 65,241 | 65,294 | 242 | 38,937 | 10,206 | 8,049 |
| 4 | 62,057 | 62,066 | 3,470 | 43,334 | 9,206 | 7,241 |
| 5 | 56,667 | 57,467 | 8,069 | 29,591 | 8,816 | 6,922 |
| 6 | 16,239 | 16,240 | 49,296 | 11,078 | 2,501 | 1,711 |

DEX 1 is tight. Its 76 remaining method IDs apply to the current partition. Method IDs include references to other classes. D8 can distribute classes differently on a future build and each DEX has its own ID tables. Type IDs bound class definitions, so reporting 65,536 minus class count as free class capacity would overstate the usable space.

The script requires the following SHA-256 values for complete JARs. Changes in ZIP packaging also require review even when entries are unchanged.

| Stage | SHA-256 |
| --- | --- |
| Disabled implementation input | `21d072843f31c0877d733abc44ae84a983d788c9d334c5daa14a62f3054e8303` |
| Stock DEX output | `d8b940f00ad8292fe28d6f11438b59c350668559b5690b7f6fb25f33b8ab4427` |
| Disabled DEX output | `7840289de2a2efa89fea84eb75d09ea804614ea6ffb13a433ce1302ab99e3bce` |

These checks cover compiler and packaging parity for the pinned graph. The small descriptor reader is an inventory aid for these artifacts. Verify actual module selection, whole bootclasspath hidden-API flags, linkage, dexpreopt and startup separately before considering any device test.
