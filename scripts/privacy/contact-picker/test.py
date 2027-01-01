"""Compile against the audited public SDK and exercise the pure validators."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

here = Path(__file__).resolve().parent
sdk = Path(sys.argv[1]) / "prebuilts/sdk/36/public/android.jar"
if hashlib.sha256(sdk.read_bytes()).hexdigest() != "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a":
    sys.exit("Public SDK 36 jar differs from the reviewed snapshot")

a = "{http://schemas.android.com/apk/res/android}"
manifest = ET.parse(here / "AndroidManifest.xml").getroot()
if any("permission" in node.tag for node in manifest.iter()) or a + "sharedUserId" in manifest.attrib:
    sys.exit("Unexpected permission or shared UID")
app = manifest.find("application")
components = [(node.tag, node.get(a + "name"), node.get(a + "exported")) for node in app]
if components != [("activity", ".PickerActivity", "false"), ("activity", ".MainActivity", "true")]:
    sys.exit("Unexpected component surface")
if app.get(a + "testOnly") != "true" or manifest.find("uses-sdk").get(a + "minSdkVersion") != "36":
    sys.exit("Expected an API 36 test-only client")
if app.get(a + "allowBackup") != "false":
    sys.exit("Unexpected backup policy")

sources = sorted((here / "src").glob("*.java"))
code = "\n".join(p.read_text() for p in sources)
if code.count(".query(") != 1 or ".query(row, new String[]{BaseColumns._ID}" not in code:
    sys.exit("Inspect projection manually")
if any(token in code for token in ("Log.", "System.out", "System.err", "requestPermissions(",
        "takePersistableUriPermission(", "getSharedPreferences(", "openFileOutput(", "rows.move",
        "grantUriPermission(", ".insert(", ".update(", ".delete(", ".applyBatch(", "setClipData(")):
    sys.exit("Inspect client side effects manually")

with tempfile.TemporaryDirectory() as classes:
    subprocess.run(["javac", "-proc:none", "--release", "17", "-cp", sdk,
                    "-d", classes, *sources, here / "HostTest.java", here / "TrialTest.java"], check=True)
    subprocess.run(["java", "-cp", classes, "org.redmagicworkstation.contactpicker.HostTest"], check=True)
    subprocess.run(["java", "-cp", classes, "org.redmagicworkstation.contactpicker.TrialTest"], check=True)
print("Client javac and manifest/source checks passed. Android runtime untested.")
