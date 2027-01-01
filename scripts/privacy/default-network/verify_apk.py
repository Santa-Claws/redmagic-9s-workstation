"""Compare the full Owner, Tailscale and default network build to a routing or default network update."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import runpy
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
LINK = runpy.run_path(str(HERE.parent / "tailscale-link/verify_apk.py"))
OWNER = LINK["OWNER"]
check = OWNER["check"]
DEFINITION = b"Lcom/android/settings/datausage/TiroDefaultNetwork;"
BASE = {"string/tiro_default_" + k for k in
           ("title", "unknown", "unavailable", "vpn", "non_vpn", "blocked")}
ROUTES = {"string/tiro_default_vpn_" + k for k in ("ipv4", "ipv6", "both", "neither")}
STRINGS = BASE | ROUTES
PREFIXES = {"string/tiro_prefix_" + k for k in
            ("default", "split", "specific", "none", "throw", "unreachable", "both", "summary")}
HINTS = {"string/tiro_hint_direct", "string/tiro_hint_limited"}
COVERAGE = {"string/tiro_coverage_" + k for k in ("all", "partial", "conflict", "none", "lockdown")}
CHECKER = {b"Lcom/android/settings/datausage/PrefixCheck" + suffix + b";"
           for suffix in (b"", b"$Node", b"$Scope", b"$Result", b"-IA")}
CHECKER_REFS = CHECKER | {b"[Lcom/android/settings/datausage/PrefixCheck$Scope;"}
RETAINED = {"string/tiro_net_blocked_" + k for k in (
    "wifi_mobile", "wifi_vpn", "mobile_vpn", "wifi", "mobile", "require_vpn", "transports_off"
)}
A, S, KEY = (LINK[k] for k in ("ANDROID", "SETTINGS", "KEY"))
ROW = (
    '            E: Preference\n'
    f'              {A}persistent(0x0101000d)=false\n'
    f'              {A}title(0x010101e1)=@string/tiro_default_title\n'
    f'              {A}selectable(0x010101e6)=false\n'
    f'              {KEY}"tiro_default_network" (Raw: "tiro_default_network")\n'
    f'              {S}isPreferenceVisible(attr/isPreferenceVisible)=false\n'
    f'              {S}searchable(attr/searchable)=false\n'
)


def compare_tables(old, new, previous_default=False, *, retained=False, previous_routes=False,
                   prefixes=False, previous_retained=False, hints=False, previous_prefixes=False,
                   coverage=False, previous_hints=False):
    before, trees = old
    after, (manifest, app, usage, nubia) = new
    names = [item.attrib["name"] for item in ET.parse(HERE / "tiro_default_network.xml").getroot()]
    expected = STRINGS | PREFIXES | HINTS | COVERAGE
    check(len(names) == len(expected) and {"string/" + key for key in names} == expected
          and STRINGS <= after, "default network names")
    check(usage.count(ROW) == 1, "unexpected default network preference attributes")
    keys = re.findall(re.escape(KEY) + r'"([^"]+)"', usage)
    check(keys.count("tiro_default_network") == keys.count("tiro_vpn_settings") == 1
          and keys.index("tiro_vpn_settings") == keys.index("tiro_default_network") + 1,
          "unexpected default network row order")
    check(before.isdisjoint(COVERAGE), "unexpected coverage baseline")
    if coverage:
        check(COVERAGE <= after and (hints or previous_hints), "missing hints or coverage")
        after = after - COVERAGE
    else:
        check(after.isdisjoint(COVERAGE), "use --coverage for VPN coverage")
    if previous_hints:
        check(coverage and not (previous_default or previous_routes or previous_retained or retained
                                or prefixes or previous_prefixes or hints)
              and STRINGS | RETAINED | PREFIXES | HINTS <= before
              and before == after and trees == new[1],
              "expected only five coverage and blocked status strings and unchanged layouts")
        return
    check(before.isdisjoint(HINTS), "unexpected policy hint baseline")
    if hints:
        check(HINTS <= after and (prefixes or previous_prefixes), "missing hints or prefixes")
        after = after - HINTS
    else:
        check(after.isdisjoint(HINTS), "use --hints for routing hints")
    if previous_prefixes:
        check(hints and not (previous_default or previous_routes or previous_retained or retained or prefixes)
              and STRINGS | RETAINED | PREFIXES <= before and before == after and trees == new[1],
              "expected only two policy hints and unchanged layouts")
        return
    check(before.isdisjoint(PREFIXES), "unexpected prefix baseline")
    if prefixes:
        check(PREFIXES <= after, "missing prefix names")
        after = after - PREFIXES
    else:
        check(after.isdisjoint(PREFIXES), "use --prefixes for prefix summaries")
    if previous_retained:
        check(prefixes and not (previous_default or previous_routes or retained)
              and RETAINED <= before and before == after and trees == new[1],
              "expected only eight prefix strings and unchanged layouts")
        return
    if retained:
        check(after >= RETAINED and before.isdisjoint(RETAINED), "unexpected retained policy delta")
        after = after - RETAINED
        if previous_routes:
            check(STRINGS <= before and not previous_default and before == after and trees == new[1],
                  "expected only seven retained policy strings and unchanged layouts")
            return
    if previous_default:
        check(BASE <= before and before.isdisjoint(ROUTES) and after == before | ROUTES,
              "unexpected route string delta")
        check(trees == new[1], "manifest or layouts changed")
        return
    check(before.isdisjoint(STRINGS), "wrong routing baseline")
    LINK["compare_tables"](old, (after - STRINGS, (manifest, app, usage.replace(ROW, ""), nubia)))


def compare_archives(old, new, previous_default=False, *, coverage=False):
    refs, declared, payload = old
    refs2, declared2, payload2 = new
    check(CHECKER_REFS.isdisjoint(refs | declared), "unexpected checker baseline")
    if coverage:
        check(CHECKER_REFS <= refs2 and CHECKER <= declared2, "incomplete prefix evaluator")
        refs2, declared2 = refs2 - CHECKER_REFS, declared2 - CHECKER
    else:
        check(CHECKER_REFS.isdisjoint(refs2 | declared2), "use --coverage for prefix evaluator")
    if previous_default:
        check(DEFINITION in refs & declared and refs == refs2 and declared == declared2
              and payload == payload2, "unexpected DEX types, definitions or ZIP inventory")
        return
    check(DEFINITION not in refs | declared and DEFINITION in declared2 & refs2,
          "unexpected default network definition")
    LINK["compare_archives"](old, (refs2 - {DEFINITION}, declared2 - {DEFINITION}, payload2))
    print("Including default network", len(declared2), "classes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--tools", type=Path, required=True)
    parser.add_argument("--previous-default", action="store_true",
                        help="baseline already contains the original default network row")
    parser.add_argument("--retained", action="store_true",
                        help="candidate adds all seven saved network policy summaries")
    parser.add_argument("--previous-routes", action="store_true",
                        help="baseline already includes default network route summaries")
    parser.add_argument("--prefixes", action="store_true", help="candidate adds VPN prefix categories")
    parser.add_argument("--previous-retained", action="store_true",
                        help="baseline already contains retained policy and route summaries")
    parser.add_argument("--hints", action="store_true", help="candidate adds two policy hints")
    parser.add_argument("--previous-prefixes", action="store_true",
                        help="baseline includes saved policy and VPN prefix summaries")
    parser.add_argument("--coverage", action="store_true", help="candidate adds prefix coverage")
    parser.add_argument("--previous-hints", action="store_true",
                        help="baseline includes prefix summaries and policy hints")
    args = parser.parse_args()
    if args.previous_hints and (not args.coverage or args.hints or args.previous_prefixes
                                or args.prefixes or args.retained or args.previous_retained
                                or args.previous_routes or args.previous_default):
        parser.error("--previous-hints requires --coverage alone")
    if args.coverage and not (args.hints or args.previous_hints):
        parser.error("--coverage requires --hints or --previous-hints")
    if args.previous_prefixes and (not args.hints or args.prefixes or args.retained
                                   or args.previous_retained or args.previous_routes or args.previous_default):
        parser.error("--previous-prefixes requires --hints alone")
    if args.previous_retained and (not args.prefixes or args.previous_default
                                   or args.previous_routes or args.retained):
        parser.error("--previous-retained requires --prefixes alone")
    if args.previous_routes and (not args.retained or args.previous_default):
        parser.error("--previous-routes requires --retained and excludes --previous-default")
    files = (args.previous, args.candidate)
    for apk in files:
        subprocess.run([args.tools / "zipalign", "-c", "-p", "4", apk], check=True, timeout=60)
        print("APK SHA-256", sha256(apk.read_bytes()).hexdigest(), flush=True)
    existing = (args.previous_default or args.previous_routes or args.previous_retained
                or args.previous_prefixes or args.previous_hints)
    compare_archives(*(OWNER["archive"](apk) for apk in files), previous_default=existing,
                     coverage=args.coverage)
    compare_tables(*(OWNER["dump"](args.tools / "aapt2", apk) for apk in files),
                   previous_default=args.previous_default, retained=args.retained,
                   previous_routes=args.previous_routes, prefixes=args.prefixes,
                   previous_retained=args.previous_retained, hints=args.hints,
                   previous_prefixes=args.previous_prefixes, coverage=args.coverage,
                   previous_hints=args.previous_hints)
    names = 4 if args.previous_default else 0 if existing else 28
    names += len(RETAINED) if args.retained else 0
    names += len(COVERAGE) if args.coverage else 0
    names += len(HINTS) if args.hints else 0
    names += len(PREFIXES) if args.prefixes else 0
    rows = "unchanged rows" if existing else "5 rows"
    delta = f"{names} string names, {rows}"
    print("PASS manifest, ZIP, alignment, VPN and Nubia checks,", delta)
    print("Verify signatures separately. Runtime behavior requires a device.")


if __name__ == "__main__":
    main()
