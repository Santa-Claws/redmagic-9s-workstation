# Does Android retain an installer request?

**Both historical Store releases remain blocked.** [Earlier publisher review](play-installer-options.md) found no ordinary install request in either base. This host fixture examines how a future publisher declaration could disappear during parsing. It cannot authorize installation.

## Offline replay

From the project root with the frozen LineageOS 23.2 source and its JDK 21, run

```sh
python3 -IB scripts/play-merge/installer-eligibility/test.py "$FROZEN"
```

The [runner](../../scripts/play-merge/installer-eligibility/test.py) rejected a one-byte source mutation and passed 31 synthetic cases. It pins the full SHA-256 of frozen `frameworks/base/core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java` and inserts original Java fragments into a [disposable host fixture](../../scripts/play-merge/installer-eligibility/Trial.java.in). No APKs, signing material or devices are used.

| Original lines | Observed behavior under the fixture |
| --- | --- |
| 184, 210–212, 800–816, 1128–1131 | All three base permission tags reach the permission parser. A top-level split permission goes to unknown-tag handling. |
| 303–313, 1389–1545 | A null literal name or SDK outside the inclusive range omits the request. An integer bound at 36 is inclusive. A noninteger maximum defaults to unbounded. An unrelated or privileged permission cannot stand in for the ordinary request. |
| 1389–1608 | Required and excluded features apply across attributes and children. Missing child names fail. Without a feature callback the parser skips feature checks. Duplicate declarations with conflicting flags fail. Different purpose sets conflict only with purpose checking enabled. |
| 3219–3236 | A fictional permission split creates an implicit name below the target threshold. The explicit declaration record remains separate. This rule is synthetic and unrelated to any real installer permission. |

## Limits for a future publisher review

The fixture supplies typed attribute values, a flat child event stream, a fake feature set, separate explicit and implicit records, and SDK and resource SDK values of 36. It exercises both purpose flag settings. Its unknown-tag stub rejects input to make dispatch visible. Android may instead skip an unknown element. No binary XML decoding, resource resolution, actual permission service or Android application runs here.

Require an [authenticated signed base and complete split inventory](play-installer-identity.md), unambiguous typed values, a known platform feature set and a retained explicit base request. Unknown features, unresolved names and malformed SDK bounds require independent review even if a host case retained the request. Inspect the committed package on a disposable product before treating the result as effective. Preserve [source approval and per-install confirmation](play-installer-consent.md), session ownership, restrictions and signer verification. A retained declaration alone grants no installation authority.
