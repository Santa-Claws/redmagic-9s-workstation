// SPDX-License-Identifier: GPL-3.0-or-later
// Linux x86_64 host ABI shims. Only the selected lifecycle functions come from upstream.
#![allow(unused_imports, dead_code, non_camel_case_types, non_snake_case)]
include!("selected.rs");

use std::process::{Child, Command};
use std::sync::atomic::{AtomicI32, AtomicUsize};
use std::sync::mpsc::{Sender, channel};
use std::time::{Duration, Instant};

static OWNED: AtomicI32 = AtomicI32::new(0);
static SIGNALS: AtomicUsize = AtomicUsize::new(0);
static STATUS: AtomicI32 = AtomicI32::new(-1);
static WAITS: AtomicUsize = AtomicUsize::new(0);

mod libc {
    use super::*;
    pub type pid_t = i32;
    pub type siginfo_t = [u64; 16];
    pub const SIGHUP: i32 = 1;
    pub const SIGTERM: i32 = 15;
    pub const WEXITED: i32 = 4;
    pub const WNOWAIT: i32 = 0x01000000;
    pub const P_PID: i32 = 1;
    unsafe extern "C" {
        #[link_name = "waitid"]
        fn wait_id(kind: i32, id: u32, info: *mut siginfo_t, flags: i32) -> i32;
        #[link_name = "waitpid"]
        fn wait_pid(pid: i32, status: *mut i32, flags: i32) -> i32;
        #[link_name = "kill"]
        fn signal_pid(pid: i32, signal: i32) -> i32;
    }
    pub unsafe fn waitid(kind: i32, id: u32, info: *mut siginfo_t, flags: i32) -> i32 {
        assert_eq!(
            (kind, id as i32, flags),
            (P_PID, OWNED.load(Ordering::SeqCst), WEXITED | WNOWAIT)
        );
        unsafe { wait_id(kind, id, info, flags) }
    }
    pub unsafe fn waitpid(pid: i32, status: *mut i32, flags: i32) -> i32 {
        assert_eq!((pid, flags), (OWNED.load(Ordering::SeqCst), 0));
        let rc = unsafe { wait_pid(pid, status, flags) };
        if rc == pid {
            OWNED.store(0, Ordering::SeqCst);
            STATUS.store(unsafe { *status }, Ordering::SeqCst);
            WAITS.fetch_add(1, Ordering::SeqCst);
        }
        rc
    }
    pub unsafe fn kill(pid: i32, signal: i32) -> i32 {
        assert!(pid > 0 && pid == OWNED.load(Ordering::SeqCst) && signal == SIGTERM);
        SIGNALS.fetch_add(1, Ordering::SeqCst);
        unsafe { signal_pid(pid, signal) }
    }
    pub fn WIFEXITED(s: i32) -> bool {
        s & 127 == 0
    }
    pub fn WIFSIGNALED(s: i32) -> bool {
        (1..127).contains(&(s & 127))
    }
    pub fn WEXITSTATUS(s: i32) -> i32 {
        (s >> 8) & 255
    }
    pub fn WTERMSIG(s: i32) -> i32 {
        s & 127
    }
}

#[derive(Clone, Copy)]
pub struct Pid(i32);
impl Pid {
    fn as_raw(self) -> i32 {
        self.0
    }
}
mod nix {
    pub mod sys {
        pub mod signal {
            pub enum Signal {
                SIGTERM,
            }
            pub fn kill(pid: crate::Pid, _: Signal) -> i32 {
                unsafe { crate::libc::kill(pid.0, crate::libc::SIGTERM) }
            }
        }
    }
}

struct Events(Sender<(i64, SessionResult)>);
impl SessionEvents for Events {
    fn on_output(&self, _: i64, _: &[u8]) {}
    fn on_exited(&self, id: i64, result: SessionResult) {
        self.0.send((id, result)).unwrap();
    }
}

fn zombie(child: &Child) {
    let limit = Instant::now() + Duration::from_secs(2);
    loop {
        let state = std::fs::read_to_string(format!("/proc/{}/status", child.id())).unwrap();
        if state
            .lines()
            .any(|s| s.starts_with("State:") && s.contains("Z (zombie)"))
        {
            return;
        }
        assert!(Instant::now() < limit);
        thread::sleep(Duration::from_millis(1));
    }
}

fn trial(mode: &str) {
    let mut child = if mode == "close" || mode == "drop" {
        Command::new("/bin/sleep").arg("5").spawn().unwrap()
    } else {
        Command::new("/bin/sh")
            .args(["-c", "exit 17"])
            .spawn()
            .unwrap()
    };
    let pid = Pid(child.id() as i32);
    OWNED.store(pid.0, Ordering::SeqCst);
    SIGNALS.store(0, Ordering::SeqCst);
    WAITS.store(0, Ordering::SeqCst);
    let manager = SessionManager::new();
    let (tx, rx) = channel();
    let id = manager
        .open_proot_spawned(
            proot::ChildProcess {
                pid,
                #[cfg(fixed)]
                armed: true,
            },
            std::fs::File::open("/dev/null").unwrap(),
            Box::new(io::sink()),
            -1,
            Arc::new(Events(tx)),
        )
        .unwrap();
    #[cfg(baseline)]
    {
        zombie(&child);
        assert!(manager.close(id));
        zombie(&child);
        assert_eq!(child.wait().unwrap().code(), Some(17));
        assert!(rx.recv().is_err());
        println!("Original left a zombie after close. Harness collected it.");
    }
    #[cfg(fixed)]
    {
        let registry = manager.sessions.clone();
        if mode == "close" || mode == "race" {
            assert!(manager.close(id));
            assert!(!manager.close(id));
        }
        let keep = if mode == "drop" {
            drop(manager);
            None
        } else {
            Some(manager)
        };
        let limit = Instant::now() + Duration::from_secs(2);
        while WAITS.load(Ordering::SeqCst) == 0 {
            assert!(Instant::now() < limit);
            thread::sleep(Duration::from_millis(1));
        }
        if mode == "natural" {
            let m = keep.as_ref().unwrap();
            let session = m.get_open_session(id).unwrap();
            assert!(session.writer.lock().unwrap().is_some());
            assert!(m.close(id));
            assert!(!m.close(id));
        }
        let status = STATUS.load(Ordering::SeqCst);
        let result = if libc::WIFEXITED(status) {
            SessionResult::Exited(libc::WEXITSTATUS(status))
        } else {
            SessionResult::Signaled(libc::WTERMSIG(status))
        };
        assert!(registry.lock().unwrap().is_empty());
        drop(keep);
        assert!(
            rx.recv_timeout(Duration::from_secs(2))
                .is_err_and(|e| e == std::sync::mpsc::RecvTimeoutError::Disconnected)
        );
        let signals = SIGNALS.load(Ordering::SeqCst);
        match mode {
            "natural" => assert_eq!((signals, result), (0, SessionResult::Exited(17))),
            "close" | "drop" => assert_eq!((signals, result), (1, SessionResult::Signaled(15))),
            _ => assert!(
                signals <= 1
                    && matches!(
                        result,
                        SessionResult::Exited(17) | SessionResult::Signaled(15)
                    )
            ),
        }
        assert_eq!(WAITS.load(Ordering::SeqCst), 1);
        assert_eq!(child.try_wait().unwrap_err().raw_os_error(), Some(10)); // ECHILD
    }
}

fn main() {
    let mut sibling = Command::new("/bin/sh")
        .args(["-c", "exit 29"])
        .spawn()
        .unwrap();
    zombie(&sibling);
    trial("natural");
    #[cfg(fixed)]
    {
        trial("close");
        trial("drop");
        for _ in 0..64 {
            trial("race");
        }
        println!("Fixed passed natural exit, explicit close, manager drop and 64 exit races.");
    }
    assert_eq!(sibling.wait().unwrap().code(), Some(29));
    println!("Unrelated exit status preserved.");
}
