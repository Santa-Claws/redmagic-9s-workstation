"""Isolated lifecycle replay of a fresh platform-compiled OwnerAttach.class."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

# Link only to this JVM surface. The separate Android 16 run covers the real
# OwnerPackages code. This replay controls when its read and close complete.
STUBS = {
    "android.os.Process": "class Process { public static int myPid() { return 42; } }",
    "android.os.IBinder": "interface IBinder { boolean isBinderAlive(); }",
    "android.app.IApplicationThread": "interface IApplicationThread { android.os.IBinder asBinder(); }",
    "android.content.pm.ApplicationInfo": """
        class ApplicationInfo { public String sourceDir = "/data/app/trial/base.apk"; }
    """,
    "android.os.Handler": """
        class Handler {
            public Runnable task;
            public int posts;
            public boolean accepting = true;
            public boolean post(Runnable work) {
                posts++;
                assert task == null;
                if (accepting) task = work;
                return accepting;
            }
        }
    """,
    "com.android.internal.os.BackgroundThread": """
        class BackgroundThread {
            public static android.os.Handler queue;
            public static android.os.Handler getHandler() { return queue; }
        }
    """,
    "com.android.server.pm.PackageManagerLocal": """
        interface PackageManagerLocal {
            interface UnfilteredSnapshot extends AutoCloseable { void close(); }
            UnfilteredSnapshot withUnfilteredSnapshot();
        }
    """,
    "com.android.server.LocalManagerRegistry": """
        class LocalManagerRegistry {
            public static java.util.function.Supplier<Object> source;
            public static <T> T getManager(Class<T> type) { return type.cast(source.get()); }
        }
    """,
}


def run(jdk, helpers, root, env):
    with TemporaryDirectory(dir=root) as temp:
        work = Path(temp)
        classes = work / "classes"
        path = Path("com/android/server/am/OwnerAttach.class")
        target = classes / path
        target.parent.mkdir(parents=True)
        code = (helpers / path).read_bytes()
        target.write_bytes(code)
        files = [Path(__file__).resolve().with_name("Replay.java")]
        for fqcn, source in STUBS.items():
            package, name = fqcn.rsplit(".", 1)
            file = work / (name + ".java")
            file.write_text(f"package {package}; public {source.strip()}\n")
            files.append(file)
        subprocess.run([jdk / "javac", "-J-Xmx160m", "-proc:none", "-sourcepath", "",
                        "-cp", classes, "-d", classes, *files],
                       env=env, cwd=work, check=True, timeout=30)
        if target.read_bytes() != code:
            raise RuntimeError("replay replaced platform bytecode")
        subprocess.run([jdk / "java", "-Xmx96m", "-ea", "-cp", classes,
                        "com.android.server.am.Replay"],
                       env=env, cwd=work, check=True, timeout=20)
