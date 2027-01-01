# Startup data on an SDK-only Binder boundary

**Disabled host experiment.** This builds an independent variant of the [version metadata test](play-sdk-config.md). It transports a fixed subset of companion 1009's config 170. The receiver constructs immutable maps for comparison. Both connection paths, the Play Store refresh and the callback reject even the valid projection. The experiment cannot install Play, start a sandbox or change app permissions.

## Replay

Use the restricted revision 6 host output, its matching companion, and a private absolute scratch directory. From the repository root run

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-policy/test.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1"
```

The runner builds a fresh observer reference, regenerates both AIDL endpoints, and checks the generated Java for changes beyond the two new descriptors across 32 transactions. The five app interfaces, reader and encoder compile using public SDK 36 alone. The full companion and framework callers still use platform intermediates. No output is installed or signed. Temporary trees are discarded.

## One reviewed dictionary

The reader checks the asset length of 12,128 bytes and SHA-256 `e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244`. Only that file selects the compiler-generated word. The two affected Binder descriptors include `.StartupV1_` followed by the entire digest. This separates the schema from the older caps and parcelable variants. A descriptor and a known word are public information. They cannot authenticate a caller. The existing process, role and file-proxy checks stay in place.

Each config argument or result uses one primitive `long`. The receiver accepts only `0xe2d1aaff4d000011` before constructing the maps. The peer supplies no strings, array sizes, parcelables, class names, expressions or executable code.

| Bits, low bit first | Meaning |
| --- | --- |
| 0–26 | 27 boolean SET values in asset order across 17 exact namespaces |
| 27–32 | Three two-bit NONE_OF conditions in encounter order. Code 1 labels coarse location and code 2 labels read contacts. These are inert data. |
| 33–34 | Two GServices SET strings, both literal `"0"` |
| 35–39 | Five disabled component settings for the GmsCore package, all mode 2 |
| 40–47 | Source revision 170 |
| 48–55 | Dictionary identifier `0xd1` |
| 56–63 | Unsupported startup projection schema `0xe2` |

The generated dictionary supplies the namespace, flag and component keys. It includes version caps 245099999 and 84459999 from the 1008 row and a single literal FIDO default-rule string. The receiver never evaluates that rule or queries a permission. Package lookup works on the decoded maps. No component state, preference, flag or OS security check changes. The dictionary costs a coordinated update of both endpoints. It deliberately has no runtime negotiation or fallback.

## Evidence and limits

The comparison uses the staged Java parser with its length, digest, strictness, line parser, namespace dispatch, version selection and typed value parsing. Only in the host oracle, the companion version is fixed to 1009 and the input is projected after digest verification to flags, version map, forced components and default flags. Stub parsing and reflective checks are replaced with assertions. Context, collections, SDK level and logging use the existing host stand-ins. The oracle compares every key, type, action, value, condition and component mode, plus the caps and default map. Mutation tests cover the nested maps and default list.

Drift tests reject unexpected sections, duplicate namespaces or keys, invalid identifiers, unknown types and conditions, changed component modes, strings and caps. A boolean change must alter the encoding. The host also rejects all 64 one-bit corruptions, the prior schema, stale same-size assets including an omitted-section edit, and truncated or extended files. A new asset, including a comment-only edit, requires review of both digest pins and the generated dictionary, fresh parity and DEX checks, and both endpoints built together. If the slot counts, meanings or ordering change, allocate a new schema and dictionary and reject the old format.

The separate full companion check still finds six types absent from API 36, with 402 SDK and 184 invalid links against the partial Veridex classpath. The [earlier inventory](play-sdk-config.md) applies to this variant. These numbers say nothing about live Binder behavior or compatibility with any particular Google release.

The dormant startup code would need a usable configuration for component lookup and persistent flag initialization. It also assumes a per-package permission set derived by the legacy parcel creator. This projection omits permission spoofing, broker bypasses and executable stubs entirely. No legacy policy is synthesized, no process is registered and no runtime update is applied. Startup, actual caller identity, cross-process Binder, lifecycle and rollback remain untested. A usable port requires independently safe handling of missing behavior before any activation.

The [notification variant](play-sdk-notices.md) removes four more platform types. The [identity helper](play-sdk-identity.md) checks ordinary Binder callers without activating any Play role. The [SDK resource gate](play-sdk-package.md) tests an unsigned, code-free resource package.
