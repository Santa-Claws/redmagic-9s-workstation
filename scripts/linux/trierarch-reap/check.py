# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline source transformation and extracted Linux lifecycle test, no upstream build."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import platform
from subprocess import run
from tempfile import TemporaryDirectory


def pinned(file, digest):
    data = file.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"wrong revision of {file.name}")
    return data.decode()


def once(src, a, b):
    if src.count(a) != 1:
        raise ValueError("ambiguous source anchor")
    return src.replace(a, b)


def patch(session, proot):
    proot = once(proot, "pub pid: Pid,", "pub pid: Pid,\n    pub(crate) armed: bool,")
    proot = once(proot, "ChildProcess { pid: child }", "ChildProcess { pid: child, armed: true }")
    proot = once(proot, "        let _ = nix::", """        if !self.armed {
            return;
        }
        let _ = nix::""")
    session = once(session, ".insert(id, session);\n        spawn_reader_file(id, reader, events);",
                   """.insert(id, session.clone());
        thread::spawn(move || reap_proot(&session));
        spawn_reader_file(id, reader, events);""")
    start = session.index("        if self.closed.swap(")
    end = session.index("            // The generic command", start)
    session = session[:start] + """        let mut owner = self.proot_child.lock().expect("session child poisoned");
        if self.closed.swap(true, Ordering::AcqRel) {
            return;
        }
        if let Some(child) = owner.take() {
            // Finish the one permitted signal before the waiter can consume the status.
            drop(child);
        } else {
""" + session[end:]
    session = once(session, "        self.writer.lock()", "        drop(owner);\n        self.writer.lock()")
    session = once(session, "fn spawn_reaper(", """// Exclusive waiter for the PRoot child. Never hold the close lock while waiting.
fn reap_proot(session: &Session) {
    let pid = session.pid;
    assert!(pid > 0);
    let mut info = std::mem::MaybeUninit::<libc::siginfo_t>::uninit();
    let ready = loop {
        // SAFETY: valid output storage. WNOWAIT keeps the child PID reserved until
        // we have synchronized with close and disabled the signal-on-drop guard.
        let rc = unsafe {
            libc::waitid(libc::P_PID, pid as _, info.as_mut_ptr(), libc::WEXITED | libc::WNOWAIT)
        };
        if rc == 0 {
            break true;
        }
        if io::Error::last_os_error().kind() != io::ErrorKind::Interrupted {
            break false;
        }
    };
    let mut owner = session.proot_child.lock().expect("session child poisoned");
    // Keep the PRoot marker so a later close never takes the process-group path.
    if let Some(child) = owner.as_mut() {
        child.armed = false;
    }
    drop(owner);
    if ready {
        let _ = wait_for_child(pid);
    }
}

fn spawn_reaper(""")
    return session, proot


def section(src, a, b):
    return src[src.index(a):src.index(b, src.index(a))]


def extract(session, proot):
    lifecycle = [
        section(session, "use std::collections", "/// An executable"),
        section(session, "pub trait SessionEvents", "    pub fn open("),
        section(session, "    fn open_proot_spawned(", "    pub fn write("),
        section(session, "    pub fn close(", "fn spawn_reader("),
        section(session, "fn spawn_reader_file(", "fn duplicate_fd("),
        section(session, "fn session_closed()", "#[cfg(test)]"),
    ]
    child = section(proot, "pub struct ChildProcess", "impl ProotSpec")
    return "\n".join(lifecycle) + "\nmod proot { use super::{Pid, nix};\n" + child + "\n}"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("session", type=Path)
    cli.add_argument("proot", type=Path)
    cli.add_argument("--export", type=Path, help="optional fresh private directory for two patched sources")
    args = cli.parse_args()
    original = (
        pinned(args.session, "36e4cf88b369d7709aa2a7ea71d0ac40f9b0c77a69903a113740385c30ae0488"),
        pinned(args.proot, "793543d0b05cba98b2fc80cdadc059ad307904a4f9f2b65d36f4a67f2cd847f4"),
    )
    fixed = patch(*original)
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("host ABI must be Linux x86_64")
    os.umask(0o077)
    here = Path(__file__).resolve().parent
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for label, sources in [("baseline", original), ("fixed", fixed)]:
            (root / "selected.rs").write_text(extract(*sources))
            (root / "main.rs").write_bytes((here / "host.rs").read_bytes())
            run(["rustc", "--edition=2024", "--cfg", label, "main.rs"], cwd=root, check=True, timeout=30)
            run([root / "main"], cwd=root, check=True, timeout=30)
    if args.export:
        dest = args.export.resolve()
        if dest.is_relative_to(here.parents[2]):
            raise ValueError("keep GPL upstream sources outside this checkout")
        dest.mkdir(mode=0o700)
        (dest / "session.rs").write_text(fixed[0])
        (dest / "mod.rs").write_text(fixed[1])


if __name__ == "__main__":
    main()
