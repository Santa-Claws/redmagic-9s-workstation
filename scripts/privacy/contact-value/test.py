"""Replay the frozen Contacts editor's text sharing path with synthetic fields."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

if len(sys.argv) != 2:
    sys.exit("Pass the frozen Android source root")
root = Path(sys.argv[1])
contacts = root / "packages/apps/Contacts"
app = contacts / "src/com/android/contacts"
core = root / "frameworks/base/core"
android = core / "java/android"


def check(path, digest, *snippets):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        sys.exit("Review source change in " + path.name)
    text = data.decode()
    if any(part not in text for part in snippets):
        sys.exit("Missing flow in " + path.name)
    return text


check(app / "model/account/FallbackAccountType.java",
      "7a77e0736fcfd32a74b6b59faca77eff34023d3e7ac57e1978715b5ac3bd1a65",
      "new EditField(Phone.NUMBER,", "new EditField(Email.DATA,")
check(app / "editor/KindSectionView.java",
      "7eca7bdcba3a51f9c1bdb987dbe3f8a57f450e1026b7523ef67b01979d301362",
      "EditorUiUtils.getLayoutResourceId(dataKind.mimeType)", "editor.setValues(dataKind, valuesDelta,")
layout = check(app / "editor/EditorUiUtils.java",
               "0f0d7b19de42c0874c8dc68f028120a8311cff791cdfb956012bc3123de8e72c",
               "return R.layout.text_fields_editor_view;")
if any("mimetypeLayoutMap.put(" + kind in layout for kind in ("Phone.", "Email.")):
    sys.exit("Review custom field")
check(contacts / "res/layout/text_fields_editor_view.xml",
      "f6dba3c7ef4e3172a271d76de2fa60e6a11c6cb8bed07a140acf9f398d5bb84f",
      "<com.android.contacts.editor.TextFieldsEditorView")
check(app / "editor/TextFieldsEditorView.java",
      "d5fcd3d5cf29efc1f06a438ef7a0fc7907ba8a8b76a5f4aedab777658d4ad542",
      "new EditText(getContext())", "final String column = field.column;",
      "entry.getAsString(column)", "fieldView.setText(PhoneNumberUtilsCompat.createTtsSpannable(value))",
      "fieldView.setText(value)")
check(app / "quickcontact/QuickContactActivity.java",
      "132d87810b7d40c13195967a89bfb13667953784e3b9015d818d1850bef4f139",
      "Contacts.CONTENT_VCARD_URI, lookupKey", "intent.putExtra(Intent.EXTRA_STREAM, shareUri)")
check(core / "res/res/values/config.xml",
      "e4c59706b1fce8c4a202e5df5fbd2e835ac6a05759728b7f4acecfc20b123342",
      '<bool name="config_textShareSupported">true</bool>')
check(android / "widget/Editor.java",
      "5c1e56f5a16600efa02518bb3fffecf004d40d8a9c676898ca2c13caf679b822",
      "if (mTextView.canShare())", "TextView.ID_SHARE, ACTION_MODE_MENU_ITEM_ORDER_SHARE")
text = check(android / "widget/TextView.java",
             "d2ebe3031bd099a04f324693ac09bd8f5078ee780a639366b0b1c37a1169bbb5",
             "case ID_SHARE:\n                shareSelectedText();")
check(android / "app/Instrumentation.java",
      "fd0486a9c4d4e9108d131a62517eac29824cee0ddd82d29b56402021c03db498",
      "intent.migrateExtraStreamToClipData(who)")
check(android / "content/Intent.java",
      "ee0a4c02cde0f2183062d4e85d9b6d2c9a4ac5e5b61110f66454756d3f1c833a",
      "migrated |= intent.migrateExtraStreamToClipData(context)",
      "new ClipData.Item(text, htmlText, null, stream)",
      "if (stream != null && isMissingGrantFlag(FLAG_GRANT_READ_URI_PERMISSION))")


def method(signature):
    start = text.index("    " + signature + " {")
    code = text[start:text.index("\n    }", start) + 6]
    return (code.replace("android.content.Intent", "Intent")
            .replace("com.android.internal.R.bool.config_textShareSupported", "SHARE_CONFIG"))


methods = "\n".join(map(method, ["public boolean hasSelection()", "public String getSelectedText()",
                                "public boolean canCopy()", "public boolean canShare()",
                                "private void shareSelectedText()"]))
template = Path(__file__).with_name("Host.java.in").read_text()
with tempfile.TemporaryDirectory() as work:
    source = Path(work) / "Host.java"
    source.write_text(template.replace("// METHODS", methods))
    subprocess.run(["javac", "-proc:none", "--release", "17", "-d", work, source], check=True)
    subprocess.run(["java", "-cp", work, "Host"], check=True)
print("11 frozen inputs matched. Android UI and delivery untested.")
