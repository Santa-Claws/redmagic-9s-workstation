"""Offline Android 16 source replay, using only a reviewed local checkout and JDK 17+."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SERVER = "service/src/com/android/server/"
UTIL = "staticlibs/framework/com/android/net/module/util/"
NET = "framework/src/android/net/"
COMPAT = "../../../frameworks/base/services/core/java/com/android/server/compat/"
PINS = {
    "common/src/com/android/net/module/util/bpf/LocalNetAccessKey.java": "048e164fb4bfcfbea9bb8f97942b7c5aa27be81f507395de7061eb0a7aa0f164",
    NET+"LinkProperties.java": "cc5aaa979101d3d4c014bf0059e1ac3689c837f1e89e0b39c08c6b08715e8cb2",
    "../../../frameworks/base/core/res/AndroidManifest.xml": "b3b23d8a4308d37f472b923d4bc488be6107737ea595c9a683ea81b7279529e5",
    SERVER+"ConnectivityService.java": "306c3feac721d618598324e54a4d55081594ac76ac82634a62e208814867855b",
    SERVER+"connectivity/PermissionMonitor.java": "a3b7cf85411cb2b525f34d900cf3ab0b8c1b5eadf190ca74b1aeae84e9fca59d",
    SERVER+"BpfNetMaps.java": "c6c88800cf78a3288e81949a73ae439b434e2626c2fcbdcbca5e4426cde5e5f9",
    UTIL+"NetworkStackConstants.java": "00d8d9a145361c74f34078853036b7a2c199c77c52141909d01854b88bf41ab6",
    UTIL+"LinkPropertiesUtils.java": "12e8be3efbbdfb3e7692c9e042fdabc743a7b1ac88307a91eb4e7e51047181c1",
    NET+"IpPrefix.java": "b5c1c0cc391f1410514689f96e23a1f8c9818b16170469d4824bd0926d304ae7",
    NET+"connectivity/ConnectivityCompatChanges.java": "541437af73ddbb6a0d0d8067e1ae3a64dc5bc131ee95529ea148bdd52991ffb9",
    "bpf/progs/netd.c": "c0ff8a22bb7cfbd1c083e744cf93560199f0e49e0ac619cd0745b7da815f0144",
    "bpf/progs/netd.h": "6eb8ca7b45cc4627c95d33bebdf7a25ed43ea922549a5325f474bc8dcec3473b",
    COMPAT+"OverrideValidatorImpl.java": "d97cc1f19e91d929547546be3cf50ffe2cb2d8bd67551de5087051a42c1a715b",
    COMPAT+"PlatformCompat.java": "233da326fc494e956fa45988ab10edef2b1479cdb6b8c0e06e143e3be1b52588",
}


def extract(src, start, end="\n    }"):
    if src.count(start) != 1:
        raise ValueError(start)
    i = src.index(start)
    return src[i:src.index(end, i)+len(end)]


def main(tree):
    inputs = {}
    for name, pin in PINS.items():
        data = (tree/"packages/modules/Connectivity"/name).read_bytes()
        if hashlib.sha256(data).hexdigest() != pin:
            sys.exit("Re-audit changed source " + name)
        inputs[Path(name).stem] = data.decode()
    java = Path(__file__).with_name("Replay.java.in").read_text()
    blocks = [extract(inputs["ConnectivityService"], decl) for decl in (
        "private void updateLocalNetworkAddresses(", "public static List<IpPrefix> getLocalNetworkPrefixesForAddress(",
        "private void addLocalAddressesToBpfMap(", "private void removeLocalAddressesFromBpfMap(",
        "private void addLocalDnsesToBpfMap(", "private void removeLocalDnsesFromBpfMap(")]
    blocks += [extract(inputs["NetworkStackConstants"], "public static final List<IpPrefix> "+name, ");")
               for name in ("IPV4_LOCAL_PREFIXES", "MULTICAST_AND_BROADCAST_PREFIXES")]
    blocks += [extract(inputs["LinkPropertiesUtils"], "public static class CompareResult<T>"),
               extract(inputs["PermissionMonitor"], "void setLocalNetworkPermissions(")]
    java = java.replace("/*SERVICE*/", "\n".join(blocks))
    java = java.replace("/*PREFIX*/", "\n".join(extract(inputs["IpPrefix"], "public boolean "+m+"(")
                                              for m in ("contains", "containsPrefix")))
    java = java.replace("/*GATE*/", extract(inputs["PermissionMonitor"],
                         "public boolean shouldEnforceLocalNetRestrictions(", "\n        }"))
    java = java.replace("@Nullable ", "").replace("@NonNull ", "")
    java = java.replace("/*CHANGE*/", extract(inputs["ConnectivityCompatChanges"],
                        "public static final long RESTRICT_LOCAL_NETWORK =", ";"))
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)/"Replay.java"
        path.write_text(java)
        subprocess.run([shutil.which("java") or "java", "-Xmx96m", "-XX:ActiveProcessorCount=1",
                        "-XX:+UseSerialGC", "-XX:-UsePerfData", "-Djava.io.tmpdir="+temp,
                        "-cp", temp, str(path)], cwd=temp, env={}, check=True, timeout=30)
    print(f"{len(inputs)} source pins verified. Synthetic map results only.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 -IB test.py FROZEN_ANDROID_ROOT")
    main(Path(sys.argv[1]))
