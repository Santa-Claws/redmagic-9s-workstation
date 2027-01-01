# Offline API graph extraction

Use the [disabled preview](play-preview.md) and its completed [offline graph](play-graph.md) with the matching frozen source and original built output. Keep all four trees read-only. The extractor accepts the pinned tiro graph layout only. It reads Ninja fragments as data and never runs their commands.

```sh
dir=scripts/play-merge/api-graph
python3 -IB "$dir/extract.py" "$GRAPH_OUT" "$STOCK_OUT" "$FROZEN" "$PREVIEW"
python3 -IB "$dir/test.py" "$GRAPH_OUT" "$STOCK_OUT" "$FROZEN" "$PREVIEW"
```

Both output arguments point to directories containing `soong/`. The preview argument points to the parent of `tree/`. Import `extract` from that script directory and call `extract.load(graph_out, stock_out, frozen, preview)`. It returns a dictionary keyed by `public`, `system`, `module-lib` and `test`. Stop on any exception.

Each immutable record describes one non-updatable stubs module.

* `module` names the module. `manifest` is the actual absolute raw file backing its Metalava sbox manifest. Treat its contents as data.
* `rsp` holds ordered explicit words for `everything.metalava.rsp`, including non-Java inputs. Preserve all words and join with one ASCII space.
* `aidl_flags` holds include flags and the minimum SDK flag. `aidl_groups` lists inputs per shard in compiler order. Some Ninja edges list the same inputs in a different order. The extractor compares their multisets.
* `dependencies` preserves implicit inputs including the manifest destination. `generated` preserves repeated output-tree input references except that destination. `outputs` includes explicit and implicit outputs. Tuple paths are relative to the logical source root. Resolve `out/` under the appropriate isolated output tree.

## Observed comparison

Each of the four Metalava command lines matched stock byte for byte. The complete manifests differ and have separate pins. Stock response words reproduce the materialized response files exactly. Each preview surface adds 37 Java words to reach 5,503 response words and 76 implicit inputs. The common AIDL sequence grows by eight files to 2,330 across 47 shards. Existing words retain their order when additions are removed.

The extractor verifies the selected module blocks and raw manifests with SHA-256. The SHA-1 filename serves as an additional Soong layout check. Two aggregate SHA-256 pins cover 8,488 original source inputs and the union of 1,279 generated inputs and 35 original outputs. Each aggregate hashes sorted logical paths followed individually by a zero byte and the binary SHA-256 digest of the file. Preview validation checks the overlay separately. The five integration tests cover inventory, unsafe paths, wrong graph selection, changed commands or input order and incomplete generated inputs.

These checks establish replay inputs for this particular snapshot. They do not validate the entire graph or prove that reused generated files remain correct after a source change. Regenerate the 47 AIDL source jars per surface in isolated scratch or reuse identical independently verified regeneration results. Review other changed generators before reusing stock artifacts. Metalava execution, API comparison and a full platform build remain separate tests. Review graph changes before updating any pins.
