# Disabled Android 16 service module replay

The [156-file source overlay](play-services-source.md) now has a whole-module check for `services.core.unboosted`. This uses the stock Lineage graph and reconstructs its changed inputs in a private directory. No Android checkout, installed image, privilege, permission, or application changes are needed.

An independent graph remains outstanding. A prior isolated graph recorded about 23 GiB peak memory during Soong bootstrap alone. That exceeds the 12 GiB replay budget before any Ninja output storage. The targeted check instead answers whether the **complete** service module compiles against the candidate platform headers, including untouched Java callers and generated code.

## Run

Use the trusted read-only Android 16 snapshot and matching stock intermediates required by the source staging step. Point `SOURCE_RUN` at the **directory name** of its successful private result.

```sh
umask 077
python3 -IBu scripts/play-merge/services-graph/test.py "${LAB:?set the private lab}" \
    "$LAB/companion-lab/services-source/${SOURCE_RUN:?set the staging run name}"
```

The script expects over 7 GiB of available disk and 12 GiB of available memory at stage boundaries. It runs tools sequentially with at most four active JVM processors and a maximum Java heap of 5,800 MiB. Temporary work under `companion-lab/services-graph` occupied about 381 MiB here. It is removed on ordinary exit. The script reads the pinned Ninja fragments as data. It never executes shell commands from the graph.

## Controls and results

1. Verify the complete overlay, stock preimages, relevant Ninja shards, source lists, Java dependencies, system modules, processors and build configuration. Recreate the candidate core header from 6,656 ordinary sources and 480 source archives including regenerated Binder inputs. Recreate the AM/WM archive through the Android ProtoLog tool.
2. Follow the actual downstream header chain. Apply both framework-minus-apex JarJar passes, merge all 37 inputs to the framework header and apply the final framework repackaging rules. The four stock control files matched byte for byte. Both corresponding framework classpath entries change for the candidate.
3. Rebuild the service header with Turbine. Keep the other 151 classpath entries and all eight source archive roles. The stock header matches byte for byte. Feeding the changed services the two **stock** framework headers instead must fail at `GosPackageState`. Replacing both allows the complete candidate header to build.
4. Compile every ordinary and generated source with JDK 21 against the matching self header and framework classpath. Run the stock ChangeId and Immutability processors. The replay combines the 43 javac shards into a single invocation per profile. Each of the 7,172 stock class files matched its original shard byte for byte. Both runs emitted the existing source-version warning from ChangeIdProcessor and deprecation and unchecked-operation notes.

| Input or output | Stock | Disabled candidate |
| --- | ---: | ---: |
| Ordinary Java sources | 2,062 | 2,082 |
| Java sources extracted from eight archives | 516 | 517 |
| Implementation classes | 7,172 | 7,200 |

The replay pins the names and bytes of all 5,851 emitted candidate header classes and all 7,200 implementation classes. The candidate header jar also contains transitive dependency metadata under `META-INF/TRANSITIVE/`. Turbine recorded the temporary path of the rebuilt framework in 1,582 of 1,683 dependency records and in zero emitted classes. Its whole-file digest therefore varies across scratch directories. Those metadata records are used unchanged for javac and excluded from the candidate class digest. The stock control checks the entire original header digest. Header and implementation agree on all 28 added classes and the two renamed ProtoLog implementation classes. The latter names depend on the ordered input list and the path to the log groups jar. Of the common class names, 15 header entries and 216 implementation files changed bytes. These counts include generated references and line number changes. They do not count behavioral changes.

## Remaining work

The first independent graph must still verify new file selection, order, sharding and transitive dependencies. This check retains unchanged stock inputs, including seven generated service archives. It does not rebuild the entire boot implementation or validate every consumer of changed service interfaces. The final repackaging, priority boosting, optimization, dexpreopt and installation paths remain untested. No device or runtime result follows from this check. Compatibility stays disabled.
