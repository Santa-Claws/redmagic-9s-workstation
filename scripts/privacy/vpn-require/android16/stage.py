"""Stage private Java-only Robolectric inputs for the host test runner."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEST = "com.android.settings.datausage.RequireVpnTest"


def stage(frozen: Path, out: Path):
    if out.is_symlink() or not out.is_dir() or any(out.iterdir()):
        raise ValueError("use a fresh private test source directory")
    manager = frozen / "frameworks/base/core/java/android/net/NetworkPolicyManager.java"
    data = manager.read_bytes()
    if sha256(data).hexdigest() != "fdcf908dbf7caf3ce64c63d32a547e2086229b702eaa9260a32b60818db8c0fa":
        raise ValueError("review policy constants")
    helper = (HERE.parent / "TiroRequireVpn.java").read_bytes()
    if sha256(helper).hexdigest() != "2dce40e2842a51ccf94766334a12abd1cdebf7edac63eb54110a3ddf1b098c40":
        raise ValueError("review changed action")
    # Reconstruct the old click handlers only for an in-memory negative control.
    text = helper.decode()
    old = text[:text.index('cancel, (d, which)')] + 'cancel, null)\n' + text[
        text.index('                .setPositiveButton'):]
    old = (old[:old.index('                    // Button')]
           + '                    if (!stopped && d == dialog) {\n'
           + old[old.index('                        dialog = null;'):])
    if sha256(old.encode()).hexdigest() != "1d3fc3146035a44452acb3e1daec8dd9b080a205281726ca785646a09bbb9c41":
        raise ValueError("unrecognized negative control")
    # android-all lacks the Lineage-only constants. Keep the real manager calls.
    (out / "deps").mkdir()
    (out / "PolicyBits.java").write_text(
        "package com.android.settings.datausage;\nfinal class PolicyBits {\n"
        + "".join(data.decode().splitlines(keepends=True)[79:113]) + "}\n")
    def adapt(source):
        return source.replace("import static android.net.NetworkPolicyManager.",
                              "import static com.android.settings.datausage.PolicyBits.")

    (out / "TiroRequireVpn.java").write_text(adapt(text))
    # Only the separate test classes accept a synthetic non-certificate.
    pin = ", ".join(str(v if v < 128 else v - 256) for v in sha256(b"\x07").digest())
    for cls, src in (("TrialRequireVpn", text), ("OldRequireVpn", old)):
        trial = adapt(src).replace("TiroRequireVpn", cls).replace(
            "org.redmagicworkstation.routecheck", "org.example.hostonly")
        (out / (cls + ".java")).write_text(
            trial.replace("TRIAL_PIN = {};", "TRIAL_PIN = {" + pin + "};"))
    for name in ("R.java", "Preference.java", "RequireVpnTest.java"):
        (out / name).write_bytes((HERE / name).read_bytes())
