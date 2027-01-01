"""Generate only the two changed Settings files outside the frozen source tree."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SCREEN = Path("src/com/android/settings/applications/AppStorageSettings.java")
STRINGS = Path("res/values/tiro_owner_access.xml")


def read(path, pin):
    source = path.read_bytes()
    if sha256(source).hexdigest() != pin:
        raise ValueError(f"Review changed {path.name}")
    return source.decode()


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError("Unexpected Settings anchor")
    return text.replace(before, after)


def stage(settings, dest):
    settings, dest = settings.resolve(), dest.resolve()
    if dest.is_relative_to(settings):
        raise ValueError("Output must be separate from Settings")
    source = read(settings / SCREEN, "717645f630ac4a2d6c74abfbbe0c7ddc4c53e515ba3ce31f41ee6fed333790fd")
    read((settings / SCREEN).with_name("AppInfoBase.java"),
         "52490af9073856af058e6777b736059d73b31b30a2097906e2adb4371393c551")
    if (settings / STRINGS).exists():
        raise FileExistsError(STRINGS)
    source = replace(source, "mClearUriButton.setText(R.string.clear_uri_btn_text);",
                     """mClearUriButton.setText(isOwnerInstagram()
                ? R.string.tiro_owner_access_review : R.string.clear_uri_btn_text);""")
    anchor = """            } else {
                clearUriPermissions();"""
    source = replace(source, anchor, """            } else if (isOwnerInstagram()) {
                reviewOwnerAccess();
            } else if (mAppEntry != null && mAppEntry.info != null
                    && (!OWNER_INSTAGRAM.equals(mAppEntry.info.packageName)
                            || (mUserId != 0 && mUserId == UserHandle.myUserId()))) {
                clearUriPermissions();""")
    marker = "    private void clearUriPermissions() {"
    source = replace(source, marker, (HERE / "OwnerAccess.java.in").read_text() + "\n" + marker)
    dest.mkdir()
    for relative, contents in [(SCREEN, source), (STRINGS, (HERE / STRINGS.name).read_text())]:
        (dest / relative).parent.mkdir(parents=True)
        (dest / relative).write_text(contents)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stage.py FROZEN_SETTINGS NEW_OVERLAY")
    stage(Path(sys.argv[1]), Path(sys.argv[2]))
