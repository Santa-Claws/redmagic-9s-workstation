# SPDX-License-Identifier: Apache-2.0
"""Run pinned Android 16 authority resolution inside the Core receipt test."""
from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "sdk-core-admission"
if sha256((BASE / "test.py").read_bytes()).hexdigest() != "02535b388d2b6427174a7dc651910b77579ed6057efcfd19b29fa92711850e4b":
    raise SystemExit("changed admission test")
admission = runpy.run_path(str(BASE / "test.py"))
verify, once, require = (admission[k] for k in ("verify", "once", "require"))
extend = runpy.run_path(str(HERE / "authority.py"))["extend"]


def method(src, signature):
    require(src.count(signature) == 1, "changed method")
    i = src.index(signature)
    return src[i:src.index("\n    }", i) + 6]


def lookup(frozen, body):
    pm = frozen / "frameworks/base/services/core/java/com/android/server/pm"
    engine = verify(pm / "ComputerEngine.java",
                    "b6c8a328ed9e40683a92e0641de9961d3080307000ab9475db12cffc843b8147").read_text()
    resolver = verify(pm / "resolution/ComponentResolverBase.java",
                      "ca5073d3da3513d398858e54e6ac45de71014ece67deed98dbbdb3be3d70e681").read_text()
    verify(pm / "Computer.java", "315ba40c4b9a1b6bbc33d707334d2a735b977d33d6c34cc24e3cdfcdfcc2f22b")
    verify(frozen / "frameworks/base/core/java/android/content/ContentProvider.java",
           "5f760fb17533f2717dd33a3fc42d39e0393bd53c692438d331d2da89a6b24e09")
    resolve = method(engine, "    public ProviderInfo resolveContentProvider(")
    resolve = once(resolve, "final UserManagerInternal", "final Lookup")
    query = method(resolver, "    public ProviderInfo queryProvider(")
    query = once(query, "Computer computer", "Lookup computer")
    query = once(query, "mProvidersByAuthority.get", "registry.mProvidersByAuthority.get")
    require(query.count("PackageInfoUtils.") == 2, "provider generation changed")
    query = query.replace("PackageInfoUtils.", "PackageInfoTrial.")
    same = [method(engine, "    public final boolean isCallerSameApp(String packageName, int uid" + suffix)
            for suffix in (")", ", boolean")]
    # Only the ordinary same-app branch is in scope. Never synthesize a permit for any other case.
    filt = method(engine, "    public final boolean shouldFilterApplication(@Nullable PackageStateInternal ps,\n"
                  "            int callingUid, @Nullable ComponentName component,\n"
                  "            @PackageManager.ComponentType int componentType, int userId, boolean filterUninstall,")
    filt = filt[:filt.index("        if (callerIsInstantApp) {")] + """
        throw new AssertionError("outside ordinary same-app visibility branch");
    }"""
    body = once(body, "import android.annotation.NonNull;", """import android.annotation.NonNull;
import android.annotation.Nullable;
import android.content.ContentProvider;
import android.os.Process;
import android.os.UserHandle;
import com.android.server.pm.PackageArchiver;
import com.android.server.uri.UriGrantsManagerInternal;
import static android.content.ContentProvider.isAuthorityRedirectedForCloneProfile;
import static com.android.server.pm.PackageManagerServiceUtils.isSystemOrRootOrShell;""")
    body = once(body, "        return filtered;", """        mPackages.put(ps.getPackageName(), ps.getPkg());
        if (resolving) visibilityChecks++;
        return shouldFilterApplication(ps, uid, c, type, id, false, true)
                || (resolving ? filterAuthority : filtered);""")
    body = once(body, "if (denied ||", "if ((resolving ? denyAuthority : denied) ||")
    return body.rstrip()[:-1] + "\n".join([(HERE / "Methods.java.in").read_text(), *same, filt,
                                          resolve, query]) + "\n}\n"


def compile_trial(frozen, stock, root, env, template, identity):
    verify(BASE / "Cases.java.in", "e9b8fcaeaf4458b20c701c78e6e0b396b9aaa4bc3a2a5504fb88d90a7113ece1")
    verify(BASE / "Lookup.java.in", "3aa5428b3205617aa07b3921c86bacba6f16855b1a35a3d1af7495a27c9176cc")
    source = (BASE / "OwnerAdmission.java").read_text()
    updated = extend(source)
    try:
        extend(source + " ")
    except ValueError:
        pass
    else:
        raise AssertionError("unpinned input accepted")
    template = admission["compile_trial"](frozen, stock, root, env, template, identity)
    prior = admission["sources"](frozen)
    host = once(prior["Host"], "four Computer methods", "five Computer methods")
    host = once(host, "default ->", 'case "resolveContentProvider" -> lookup.resolve(arguments);\n                default ->')
    target = root / "authority"
    target.mkdir()
    inputs = []
    for name, text in {"Lookup": lookup(frozen, prior["Lookup"]), "Host": host,
                       "OwnerAdmission": updated}.items():
        path = target / (name + ".java")
        path.write_text(text)
        inputs.append(path)
    base, out = stock / "soong/.intermediates", root / "compiled"
    system = base / "build/soong/java/core-libraries/legacy-core-platform-api-stubs-system-modules/android_common/system"
    cp = str(out) + os.pathsep + admission["provider"]["server"]["service_path"](stock, base)
    subprocess.run([frozen / "prebuilts/jdk/jdk21/linux-x86/bin/javac", "-proc:none", "--system",
                    system, "-sourcepath", "", "-cp", cp, "-J-Xmx768m", "-XDstringConcat=inline",
                    "-d", out, *inputs], cwd=root, env=env, check=True, timeout=90)
    template = once(template, "        int before = lookup.calls;", """        int before = lookup.calls;
        int resolutions = lookup.resolutions;""")
    template = once(template, "        assertEquals(calls, lookup.calls - before);",
                    """        assertEquals(calls, lookup.calls - before);
        if (calls == 0) assertEquals(resolutions, lookup.resolutions);""")
    return template.rstrip()[:-1] + (HERE / "Cases.java.in").read_text() + "}\n"


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 7:
        raise SystemExit("test.py FROZEN STOCK_OUT PREVIEW_TREE CATALOG HOST_INPUTS SCRATCH")
    admission["provider"]["server"]["client"]["trial"](*(Path(v).resolve(strict=True) for v in sys.argv[1:]),
                                                       server=compile_trial, companion=1011)
