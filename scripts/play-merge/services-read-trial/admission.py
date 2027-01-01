"""Exercises the review templates on disposable packages only, with a rotated caller."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
REVIEW = HERE.parent
LOCAL = "com.android.internal.gmscompat.review"
REMOTE = "app.grapheneos.gmscompat"


def read(file, pin):
    data = (REVIEW / file).read_bytes()
    if sha256(data).hexdigest() != pin:
        raise ValueError("input drift in " + file)
    return data.decode()


def section(text, start, end, replacement):
    if text.count(start) != 1:
        raise ValueError("source drift")
    left = text.index(start)
    return text[:left] + replacement + text[text.index(end, left):]


def role(text, client, lineage, change, splits):
    # Only one role exists here. Keep the rotated-signer proof and UID checks.
    text = section(text, '    private static final String CORE =', '    private static final int REQUIRED',
                   f'''    private static final String STORE = "{client}";
    private static final String OLD = "{lineage[0]}";
    private static final String MAIN = "{lineage[1]}";
''')
    text = section(text, "    private static final String[] SERVICES", "    private static void require", "")
    if splits:
        if tuple(splits) != ("config.en", "reader", "reader.config.arm64_v8a"):
            raise ValueError("unexpected trial splits")
        # Keep both real split-array comparisons and every path comparison.
        names = ", ".join('"' + split + '"' for split in splits)
        text = change(text, ("a.targetSdkVersion == 37", "a.minSdkVersion == 36 && a.targetSdkVersion == 37"),
                      ("String[] splits = core ? SERVICES : MARKET;", "String[] splits = {" + names + "};"))
    else:
        text = section(text, "                && Arrays.equals(a.splitNames, splits)", "\n    }\n",
                       """                && splits == null && a.splitNames == null
                    && a.splitSourceDirs == null && a.splitPublicSourceDirs == null);""")
        text = change(text, ("a.targetSdkVersion == 37", "a.minSdkVersion == 36 && a.targetSdkVersion == 36"),
                      ("String[] splits = core ? SERVICES : MARKET;", "String[] splits = null;"),
                      ("Arrays.equals(splits, p.splitNames)", "(p.splitNames != null && p.splitNames.length == 0)"))
    text = section(text, "            boolean core =", "\n", "")
    return change(text, ("core || STORE.equals(", "STORE.equals("),
                  ("(core ? 264032035L : 85354840L)", "1L"),
                  ("if (core) signer(p.signingInfo, OLD, MAIN, GMS);\n            else signer",
                   "signer"))


def guest(src, client, server, lineage, receiver_pin, apk, change, splits, holder):
    local = read("services-owner/OwnerCaller.java",
                 "fc9d4737b56ae4d14d32b8e2e106183cfc3afddbc21480eddf3f8936de5367a4")
    local = role(change(local, (LOCAL, client)), client, lineage, change, splits)
    (src / "OwnerCaller.java").write_text(local)
    review = read("services-peer/ReviewPeer.java",
                  "e7d17da8bfb97784f06808daee9a67838856dc5e14a4b0c08c1df3b664a9afeb")
    review = change(review, (LOCAL, client), ('SERVER_SIGNER = ""', f'SERVER_SIGNER = "{receiver_pin}"'),
                    ('SERVER_APK = ""', f'SERVER_APK = "{sha256(apk.read_bytes()).hexdigest()}"'),
                    ("SERVER_SIZE = 0", f"SERVER_SIZE = {apk.stat().st_size}"),
                    ("server ? 1011 : 179", "server ? 1 : 179"),
                    ("s.permission == null", '(SERVER + ".READ_TRIAL").equals(s.permission)'),
                    ("p.splitNames, p.permissions, p.requestedPermissions,\n                p.activities,",
                     "p.splitNames, p.requestedPermissions,"),
                    ("        String path = p.applicationInfo.sourceDir;", """        require(server && p.permissions != null && p.permissions.length == 1
                && (SERVER + ".READ_TRIAL").equals(p.permissions[0].name)
                && p.activities != null && p.activities.length == 1
                && (SERVER + ".Prime").equals(p.activities[0].name)
                && p.activities[0].enabled && p.activities[0].exported);
        String path = p.applicationInfo.sourceDir;"""))
    # Never bind a stopped target. Check both independently obtained package views.
    checks = "" if not holder else """
            int holder = pm.getPackageUid(HOLDER, 0);
            require(holder != server && holder != Process.myUid()
                    && holder >= Process.FIRST_APPLICATION_UID && holder <= Process.LAST_APPLICATION_UID
                    && Process.isApplicationUid(holder));
            state += inspect(pm, false, holder);
"""
    if holder:
        review = change(review,
            ("require(server && p.permissions", "if (server) require(p.permissions"),
            ("p.activities[0].exported);", """p.activities[0].exported);
        else require((p.activities == null || p.activities.length == 0)
                && (p.permissions == null || p.permissions.length == 0));"""),
            *holder)
    review = section(review, "            require(!pm.isPackageStopped(SERVER));\n            int server",
                     "            require(!pm.isPackageStopped(SERVER));\n            return hash",
                     """            boolean stopped = pm.isPackageStopped(SERVER);
            ApplicationInfo info = pm.getApplicationInfo(SERVER, 0);
            require(stopped == ((info.flags & ApplicationInfo.FLAG_STOPPED) != 0));
            android.util.Log.i("ADMIT_TRIAL", stopped ? "STOPPED" : "READY");
            require(!stopped);
            int server = pm.getPackageUid(SERVER, 0);
            require(server != Process.myUid() && server >= Process.FIRST_APPLICATION_UID
                    && server <= Process.LAST_APPLICATION_UID && Process.isApplicationUid(server));
            String state = local + inspect(pm, true, server);
""" + checks)
    (src / "ReviewPeer.java").write_text(review)
    run = src / "Run.java"
    code = read("services-read-trial/Session.java.in",
                "93345a6d7880c7e9fc8f7b2ae3d4111b0ac5a685f97a902473fd99d3ba817779")
    if run.read_text() != code:
        raise ValueError("unexpected lifecycle harness")
    run.write_text(change(code, ("        int uid = android.os.Process.myUid();",
                                 """        String state = new ReviewPeer().snapshot(context, claim);
        int uid = android.os.Process.myUid();"""),
                          ('return remote + "|"', 'return state + "|" + remote + "|"')))


def receiver(src, client, server, lineage, change, splits):
    read("services-caller-peer/CallerPeer.java.in",
         "a6617e345c46730bd05392d5d626f71704395fd26aee4cb9b6fae2d61c8ecfa1")
    read("services-caller-peer/generate.py",
         "91b3746072c308ca202aa405ebfbed0fc0a7f57d45b72a7b0ebe551dc4e69e7a")
    remote = run_path(str(REVIEW / "services-caller-peer/generate.py"))["source"]()
    remote = role(change(remote, (REMOTE, server)), client, lineage, change, splits)
    (src / "CallerPeer.java").write_text(remote)
    if splits:
        # The older fixture independently checked that its caller had no splits.
        # Retain that second check with the complete, ordered set for this caller.
        peer = src / "Peer.java"
        names = ", ".join('"' + split + '"' for split in splits)
        peer.write_text(change(peer.read_text(),
            ("(p.splitNames != null && p.splitNames.length != 0)",
             "!java.util.Arrays.equals(p.splitNames, new String[]{" + names + "})")))
    service = src / "Start.java"
    service.write_text(change(service.read_text(),
        ("                if (code == TRANSACTION_connect) return super.onTransact(code, in, out, flags);",
         """                CallerPeer checked = CallerPeer.capture(Start.this);
                checked.checkClaim(CLIENT);
                if (code == TRANSACTION_connect) {
                    boolean handled = super.onTransact(code, in, out, flags);
                    checked.recheck(Start.this);
                    return handled;
                }"""),
        ("                long sample = getConfig();",
         """                long sample = getConfig();
                checked.recheck(Start.this);""")))


def extend(src, is_client, client, server, lineage, receiver_pin, apk, change, splits, holder=None):
    if (client, server) != ("org.redmagicworkstation.replytrial.client",
                            "org.redmagicworkstation.replytrial.receiver"):
        raise ValueError("trial packages only")
    if len(lineage) != 2 or len(set([*lineage, receiver_pin])) != 3:
        raise ValueError("expected independent test certificates")
    if is_client:
        guest(src, client, server, lineage, receiver_pin, apk, change, splits, holder)
    else:
        receiver(src, client, server, lineage, change, splits)
