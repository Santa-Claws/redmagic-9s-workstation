# Optional PRoot child reaper

The upstream default branch reviewed here resolved to [a0015e42](https://github.com/Beauty114514/trierarch-packages/commit/a0015e42529727170ed69387de105ff9d759c5c6). The [PRoot registration path](https://github.com/Beauty114514/trierarch-packages/blob/a0015e42529727170ed69387de105ff9d759c5c6/native/src/session.rs#L181-L203) starts a reader without a waiter. [Dropping the child](https://github.com/Beauty114514/trierarch-packages/blob/a0015e42529727170ed69387de105ff9d759c5c6/native/src/proot/mod.rs#L41-L49) sends SIGTERM without consuming its exit status. This can explain lingering zombies. Correspondence between that source and the native library bundled in Trierarch 0.6.1 is unverified.

## Offline check

Use a private **local copy** of the two unmodified files from that revision, Python 3 and Rust supporting edition 2024 on Linux x86_64. The test needs procfs, a private executable temporary directory, /bin/sh and /bin/sleep. It neither fetches dependencies nor builds Trierarch.

```sh
umask 077
TMPDIR="$SCRATCH" python3 -IB scripts/linux/trierarch-reap/check.py \
  "$SOURCE/native/src/session.rs" "$SOURCE/native/src/proot/mod.rs"
```

The script checks both input digests, then compiles selected original and modified lifecycle methods in scratch. Add `--export "$SCRATCH/fixed"` for a fresh private directory containing modified session.rs and proot's mod.rs for review after tests pass. Originals stay untouched. The [native package](https://github.com/Beauty114514/trierarch-packages/blob/a0015e42529727170ed69387de105ff9d759c5c6/native/Cargo.toml) declares GPL-3.0-or-later. Retain upstream notices and observe the [license](https://github.com/Beauty114514/trierarch-packages/blob/a0015e42529727170ed69387de105ff9d759c5c6/LICENSE) for any distribution. No upstream sources or binaries are included here.

On the host the baseline left a zombie after close and the harness collected it. The proposed patch passed natural exit, explicit close, manager drop and 64 races. Each case checked one successful collection, no exit callback and an empty registry after teardown. Natural exit kept the session registered and writer present until explicit close. An unrelated child retained its exit code 29 in both runs. The harness uses real processes and kernel calls, with small ABI adapters for libc and nix, a null reader and sink writer. It checks the target before sending any signal. It does not force PID recycling.

## Lifetime and limits

[waitid with WNOWAIT](https://man7.org/linux/man-pages/man2/waitpid.2.html) observes the exact child's exit while keeping its PID reserved. The blocking wait holds no session lock. Close and the waiter then serialize on the child mutex. Either close finishes the original SIGTERM under that lock or the waiter disarms the guard while retaining the PRoot marker to prevent a later process-group signal. Only then may waitpid collect that positive PID. An interrupted wait retries. An unexpected waitid error disarms and skips collection. Such a failure may leave a child uncollected.

This requires normal waitable SIGCHLD semantics and a single owner of each child. Check for independent reapers, ignored SIGCHLD and SA_NOCLDWAIT before integration. Unexpected ownership loss defeats the numeric PID guarantee. The generic command group path, failed setup before registration, thread creation failure and children ignoring termination are outside this fix.

The PRoot branch deliberately keeps its existing callback behavior. In [NativePtySession.kt](https://github.com/Beauty114514/trierarch-app/blob/v0.6.1/app/src/main/java/app/trierarch/terminal/NativePtySession.kt#L144-L150), sessionId becomes available after native open returns. [The exit handler](https://github.com/Beauty114514/trierarch-app/blob/v0.6.1/app/src/main/java/app/trierarch/terminal/NativePtySession.kt#L206-L221) can discard an early callback or clear sessionId before the reader delivers final bytes. [DefaultTerminalViewModel.kt](https://github.com/Beauty114514/trierarch-app/blob/v0.6.1/app/src/main/java/app/trierarch/terminal/DefaultTerminalViewModel.kt#L219-L257) sets the exit listener before registering the runtime. Reusing the generic callback could race host teardown. A separate lifecycle change would need to serialize events after both registrations, drain pending output before exit delivery and cancel stale events on close.

No Android or PTY run occurred. Before deployment, verify the actual native revision, Android waitid support, callback ordering against session registration and final PTY output, then close and restart a disposable guest repeatedly. The existing Tiro Desktop build preserves upstream native bytes. This source experiment has no effect on an installed app or existing zombies.
