# Disabled framework implementation on Android 16

The [service module replay](play-services-graph.md) compiles against headers. This companion check compiles the complete Java implementation of `framework-minus-apex`, then applies the module's two relocation steps. It uses the same [disabled source candidate](play-services-source.md). It leaves the Android checkout and the phone untouched.

## Run offline

Use the private lab with the matching read-only frozen sources, trusted JDK and host tools, original stock intermediates and a completed services-graph setup. Supply the directory name of the verified services-source run.

```sh
umask 077
python3 -IBu scripts/play-merge/services-boot/test.py "${LAB:?set the private lab}" \
    "$LAB/companion-lab/services-source/${SOURCE_RUN:?set the staging run name}"
```

The shared preflight requires over 7 GiB free disk and 12 GiB available memory. Allow 1 GiB of temporary storage and up to three parallel javac processes with 2,500 MiB heaps. A successful run retains only a private `companion-lab/services-boot/passed.*/framework.jar` for subsequent host checks. It contains Java class files and compiler metadata. Keep the file out of Git and off the device.

## What the replay measured

The script parses the pinned stock Ninja shard as data. It checks the javac response files, source archives, 152 classpath entries, processor inputs and system modules. It copies reviewed sources under project-relative paths in a private working directory. Android's StaleDataclassProcessor uses those paths to locate each annotated class. All seven processors run.

| Stage | Stock control | Disabled candidate |
| --- | ---: | ---: |
| Ordinary Java sources | 6,602 | 6,656 |
| Generated Java inputs | 2,595 | 2,598 |
| Implementation classes before bundling | 25,509 | 25,609 |
| Classes after relocation and bundling | 29,439 | 29,539 |
| Final entries excluding directories and the JAR manifest | 30,878 | 30,978 |

The stock run reproduced every class in all 60 original shards. It also matched 44 generated Java files, one policy JSON file, 1,342 unsupported-API annotation records and 86 compatibility XML files. Candidate processing preserved those outputs byte for byte.

The candidate recompiles 55 replaced Java sources and three replaced AIDL bindings in their existing shards. The remaining 54 new ordinary sources and three new bindings compile in a separate shard. Rebuilding the combined, unrelocated Turbine header matters here. The stale-header control fails to compile the changed ActivityThread against the stock header at GmsCompat and GosPackageState.

For packaging, the replay batches the first JarJar pass over the local classes, merges 115 stock dependencies in graph order, then runs the framework JarJar rules. The stock control compares each named payload with its original bytes after each merge or relocation stage. Both candidate comparisons found 100 added classes, 529 classes with changed bytes and zero removals. Line information and generated references contribute to these counts. They cannot identify behavioral changes on their own.

The final candidate fingerprint is `2a3b62901a04779126c3aa23f249d8b1a7d2afb9c659933b5935eb353f3773ce`. Hash sorted UTF-8 lines of the form `name=lowercase_sha256_of_bytes\n` with SHA-256, excluding directories and `META-INF/MANIFEST.MF`. ZIP order and timestamps can vary.

## Remaining checks

Independent Soong generation must confirm source selection, shard boundaries, dependency selection and regenerated inputs. This replay deliberately reuses unchanged stock inputs and batches relocation. It stops before DEX generation, bootclasspath hidden-API processing, ART verification, dexpreopt, image construction and device startup. The unchanged annotation files alone cannot establish API compatibility or runtime behavior. Play remains disabled.
