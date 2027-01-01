# Keeping the compatibility experiment internal

This is a development check on a frozen LineageOS 23.2 snapshot. It never updates Android API text, suppresses diagnostics, builds an image or interacts with a phone. All app modules and runtime eligibility stay disabled.

## Why narrow the candidate

The [original graph](play-api-graph.md) accepted the 363-file disabled source selection. Metalava still reported 238 system and 8 module-library unflagged API errors. The system output also exposed three unplanned contact types. Public and test signature checks alone missed those issues.

The internal selection restores the original API descriptions, Context, 17 module paths including permission dialogs, and the original hidden ApplicationPackageManager constructor descriptor. It retains a separate protected constructor for the internal subclass. The two new helper methods have no unsupported-app annotations. Twenty-six new classes and four new methods remain hidden from SDK clients. This preserves the stock boundary at the cost of losing donor integration with modules like Bluetooth, Connectivity and PermissionController. Check the affected consumers and [hidden API policy](play-hidden-api.md) separately before proposing any enabled profile.

## Reproduction

Use the [offline graph setup](play-graph.md) with a read-only frozen source, the verified 363-file preview, the original **out** directory matching the frozen source and ample private scratch space outside the checkout. All inputs must be trusted, immutable during the run and free of production keys. All directories and input files have the same ownership requirements as the graph checks. Use two separate scratch directories with mode 0700. Generated code and build commands execute locally. Do not run this on untrusted Android checkouts.

```sh
p=scripts/play-merge
python3 -IB "$p/api-replay/test.py" "$SOURCE" "$PREVIEW" "$XML" "$SCRATCH"
python3 -IB "$p/graph/run.py" "$SOURCE" "$PREVIEW" "$XML" "$GRAPH_SCRATCH" --internal
python3 -IB "$p/graph/run.py" "$SOURCE" "$PREVIEW" "$XML" "$GRAPH_SCRATCH" --internal --run
```

Set GRAPH_OUT to the **out** child of the newly printed graph directory. Preserve the sibling profile, completion stamp and narrow tree. They are verified along with pins covering the actual build rules. Use the same PREVIEW argument for all checks.

```sh
replay() {
    python3 -IB "$p/api-replay/replay.py" "$SOURCE" "$PREVIEW" "$XML" \
        "$STOCK_OUT" "$GRAPH_OUT" "$SCRATCH" "$@"
}
replay --control
replay --internal
replay --control --run
replay --internal --run
```

A run with only `--run` uses the original 363-file candidate for the negative control. Use the original preview graph for that case. Expect failure. The private child contains a diagnostic log and its own **out** tree. Keep the entire working directory private.

## Checks and limits

* A segregated Linux namespace has read-only source, temporary writable output, a fresh home and no network, personal files or USB access. The runner uses the pinned build commands for the four non-updatable Android surfaces. It does not invoke a full Ninja build.
* For the narrowed selection, 2,330 AIDL sources are compiled into 47 source archives. The four verified rule sets agree on inputs, flags and order, so each archive is generated once and copied to all four target paths. Other generated inputs are pinned to the original output. This leaves transitive generator changes untested.
* Both current and removed signatures must agree with the frozen Android API files. Output checks include annotations, stubs, baselines and reports. Only the two known absolute checkout prefixes in Metalava sandbox baseline entries are normalized. Sandbox identifiers remain part of the comparison.
* For existing lint messages, only the line number may move. The checker requires identical filename, severity, diagnostic, order, line endings, source line and two adjacent source lines on one side. New, removed, reordered and edited diagnostics fail the comparison. Existing baseline errors remain visible. The control permits no moved diagnostics.
* The stock replay matched all 35 outputs. The narrowed replay matched 9 public, 9 system, 9 module-library and 8 test outputs. Respectively 357, 458, 457 and 467 diagnostic locations moved with matching source. These totals count the same locations again across surfaces.

These results cover the selected Metalava rules. They cannot establish hidden API accessibility, provider enforcement, unprivileged installation, OTA safety or device behavior.

The [restricted profile](play-restricted.md) further removes loader and foreground hooks and adds scope validation. All 35 comparisons were repeated for that exact profile.
