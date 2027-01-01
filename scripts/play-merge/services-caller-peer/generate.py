"""Compose review-only Java sources. Never change the inputs or write a module."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWNER = HERE.parent / "services-owner"
SDK = HERE.parent / "services-sdk"


def read(file, digest):
    data = file.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("review input drift: " + file.name)
    return data.decode()


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError("unexpected source marker")
    return src.replace(old, new)


def source():
    owner = read(OWNER / "OwnerCaller.java",
                 "fc9d4737b56ae4d14d32b8e2e106183cfc3afddbc21480eddf3f8936de5367a4")
    # Keep the signer/state checks identical. The service can see installed
    # metadata only. It cannot inspect a caller's loaded process or Context.
    head = owner[:owner.index("    /** Worker thread only.")]
    head = once(head, "com.android.internal.gmscompat.review", "app.grapheneos.gmscompat")
    head = once(head, "android.app.Application", "android.os.Binder")
    head = once(head, "    private OwnerCaller() {}\n\n", "")
    head = once(head, "/** Local comparison only. Never use as peer authentication or a release decision. */\n"
                "final class OwnerCaller {", "/** Per-call evidence only. No role or release eligibility. */\n"
                "final class CallerPeer {")
    path = owner[owner.index("            String token"):owner.index("            checkApp(ctx.")]
    installed = owner[owner.index("            require(mainProcess.equals(p.packageName)"):]
    installed = once(installed, "            // The initial launch snapshot can predate the system clearing FLAG_STOPPED.\n", "")
    installed = once(installed, "            return hash(", "            String state = hash(")
    installed = once(installed, "        } catch (", """            require(uid == Binder.getCallingUidOrThrow());
            return new CallerPeer(uid, name, state);
        } catch (""")
    body = (HERE / "CallerPeer.java.in").read_text()
    return head + body + (path + installed).replace("mainProcess", "name")


def guarded():
    read(SDK / "AndroidManifest.xml",
         "dd56cdf1b92649eca530d7dfe39395f6b02cd22a02f721b25f14c4f9cb683d62")
    receiver = read(SDK / "GmsCompatService.java",
                    "ace1fd7d61904b09eb1acf0067f4b969a5f9aafcb67cc9afe3a5021e539e20a1")
    # Keep the closed gate first. No additional lookups on rejected traffic.
    receiver = once(receiver, "            SdkIdentity.requireRole(owner, null);",
                    """            String resolved = SdkIdentity.requireRole(owner, null);
            CallerPeer.capture(owner).checkClaim(resolved);""")
    receiver = once(receiver, "            long value = Snapshot.read(owner);",
                    """            CallerPeer peer = CallerPeer.capture(owner);
            peer.checkClaim(expected);
            long value = Snapshot.read(owner);""")
    return once(receiver, "            return value;", """            peer.recheck(owner);
            return value;""")
