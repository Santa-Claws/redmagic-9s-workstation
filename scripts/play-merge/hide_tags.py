"""Repair two Metalava InvalidJavadoc warnings on a verified in-memory overlay."""
from trim import digest

PIN = "062fef09c8ac11fa4ee3eacfaa98107cd5864e7694543288b640f7065d9fcc84"
CORE = "frameworks/base/core/"


def repair(files):
    if digest(files) != PIN:
        raise ValueError("preview revision changed")
    corrected = files.copy()
    for path, field in (
        ("content/pm/PackageInstaller.java", b"public long maxAllowedVersion"),
        ("os/Parcel.java", b"public boolean mCallMaybeOverrideBinder"),
    ):
        name = CORE + "java/android/" + path
        data = files[name]
        if data.count(b"{@hide}") != 1 or field not in data.split(b"{@hide}")[1][:200]:
            raise ValueError(f"unexpected Javadoc for {name}")
        corrected[name] = data.replace(b"{@hide}", b"@hide")
    return corrected
