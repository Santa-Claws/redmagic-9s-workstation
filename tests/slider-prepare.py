"""Build the USB payload in memory and test the installers in an isolated HOME."""
from pathlib import Path
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/slider"))
from prepare import bundle

with tempfile.TemporaryDirectory() as root:
    home = Path(root)
    profiles = home / "config/profiles"
    profiles.mkdir(parents=True)
    tree = home / "rootfs/trierarch-arch"
    (tree / "root").mkdir(parents=True)
    original = profiles / "trierarch-arch-proot-hyprland.toml"
    template = 'id = "base"\nname = "Original"\nruntime = "proot"\ncommand = "exec dbus-run-session"\n'
    original.write_text(template)
    data = bundle()
    assert data == bundle()
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        assert sorted(archive.getnames()) == [
            "bridge.sh", "health.sh", "install.sh", "session.sh", "trierarch-audio-profile.sh"]
        archive.extractall(home / "rm9s-usb", filter="data")
    cmd = ["sh", "-ec", "trierarch() { test \"$1\" = status; }; "
           ". rm9s-usb/trierarch-audio-profile.sh; sh rm9s-usb/install.sh"]
    subprocess.run(cmd, check=True, cwd=root, env=dict(os.environ, HOME=root))
    for name in ("slider", "rm9s"):
        item = tomllib.loads((profiles / f"{name}.toml").read_text())
        assert item["id"] == name and item["audio"]["backend"] == "pipewire"
        assert ("rm9s-session.sh" in item["command"]) == (name == "slider")
    assert original.read_text() == template
    assert (tree / "tmp/rm9s-mode").is_fifo()
    print("PRoot profile staging passed")
