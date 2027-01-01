"""Exercise the SDK compile classpath guard with synthetic class entries."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_sdk import apply_sdk


def exercise(root):
    jar = root / "fixture.jar"

    def check(*names):
        with ZipFile(jar, "w") as z, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            for n in names:
                z.writestr(n, b"fixture")
        apply_sdk.check_dependencies([jar])

    check("androidx/annotation/Nullable.class", "android/support/old/Legacy.class",
          "javax/annotation/Test.class", "com/android/settingslib/Test.class", "META-INF/NOTICE")
    cases = [(n + "/Fixture.class",) for n in ("android", "java", "javax", "dalvik", "sun",
             "com/android", "app/grapheneos", "org/apache/harmony", "android/supporter",
             "com/android/settingslibrary", "javax/annotations", "a/../android", "a/.",
             "META-INF/versions/17/android", "/android", "a/", "com\\android")]
    cases.append(("a/Fixture.class", "a/Fixture.class"))
    for names in cases:
        try:
            check(*names)
        except ValueError as error:
            if not str(error).startswith(("dependency defines a reserved type ", "ambiguous dependency class ")):
                raise
        else:
            raise AssertionError("class escaped check " + str(names))
    print("Rejected", len(cases), "reserved or ambiguous class inputs")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
