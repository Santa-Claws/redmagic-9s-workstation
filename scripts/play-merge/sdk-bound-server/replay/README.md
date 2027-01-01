# Attach lifecycle replay

The server runner calls `run(jdk, helpers, root, env)` from test.py with the JDK bin directory, platform helper class root, private scratch directory and restricted environment. It copies the newly compiled OwnerAttach.class alone into temporary storage and checks that compiling the harness leaves it intact.

Replay.java uses a manually drained handler and a distinct active thread forwarding the same Binder identity. It tests one-shot consumption, rejected starts, handler refusal, record replacement, lost readiness, changed identity and cleanup on PM exceptions. Sixteen changes are applied before finish, after queuing and during PM review. The final group invokes the private review method directly to assert the otherwise discarded result. The PM doubles check both monitors at lookup, acquisition, review and close.

The real code under test is the observer bytecode. Binder, AMS, process fields, PM, OwnerPackages and handler behavior are JVM doubles. This tests specific interleavings deterministically. Actual Binder ownership, Android lock scheduling, startup latency, process death and PM snapshot behavior require independent evidence. No result grants permission or starts another process on Android.
