// SPDX-License-Identifier: GPL-3.0-or-later
package org.redmagicworkstation.desktop;

import android.app.*;
import android.content.BroadcastReceiver;
import android.os.*;
import android.system.*;
import android.util.Log;
import android.widget.Toast;
import java.io.*;
import java.util.concurrent.*;

public final class Desktop extends Application implements Application.ActivityLifecycleCallbacks {
    private static final String TAG = "TiroDesktop";
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile Activity front;
    private volatile int generation;
    private long lastRun;
    private boolean requested;
    private static final String FIFO = "rootfs/trierarch-arch/tmp/rm9s-mode";

    // The profile can stay "running" while only its audio helpers remain.
    // Require both a missing listener and an absent compositor before cleanup.
    private boolean listener(boolean exit) throws Exception {
        File pipe = file(FIFO);
        if (!OsConstants.S_ISFIFO(Os.lstat(pipe.getPath()).st_mode))
            throw new IOException("unexpected pipe");
        FileDescriptor fd;
        try {
            fd = Os.open(pipe.getPath(),OsConstants.O_WRONLY | OsConstants.O_NONBLOCK |
                         OsConstants.O_CLOEXEC | OsConstants.O_NOFOLLOW,0);
        } catch (ErrnoException e) {
            if (e.errno == OsConstants.ENXIO) return false;
            throw e;
        }
        try {
            if (!OsConstants.S_ISFIFO(Os.fstat(fd).st_mode)) throw new IOException("invalid fifo");
            if (exit) {
                byte[] msg = "idle-exit\n".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
                if (Os.write(fd,msg,0,msg.length) != msg.length) throw new IOException("short write");
            }
            return true;
        } finally { Os.close(fd); }
    }

    private boolean gone() throws Exception {
        if (listener(false)) return false;
        String result = command("/system/bin/sh","-c",
            "pidof Hyprland >/dev/null; [ $? -eq 1 ] && echo absent || echo unknown");
        return "absent".equals(result);
    }

    private boolean clearExited() throws Exception {
        if (!requested || !gone()) return false;
        Thread.sleep(90);
        if (!gone()) return false;
        if (!stopped()) cli("stop");
        return true;
    }

    @Override public void onCreate() {
        super.onCreate();
        registerActivityLifecycleCallbacks(this);
    }

    private File file(String path) { return new File(getFilesDir(), path); }

    private String command(String... args) throws Exception {
        ProcessBuilder b = new ProcessBuilder(args).directory(getFilesDir());
        String lib = getApplicationInfo().nativeLibraryDir;
        b.environment().clear();
        b.environment().put("PATH", lib + ":/system/bin:/system/xbin");
        b.environment().put("HOME", getFilesDir().getPath());
        b.environment().put("TRIERARCH_FILES_DIR", getFilesDir().getPath());
        b.environment().put("TRIERARCH_NATIVE_LIB_DIR", lib);
        b.environment().put("TMPDIR", getCacheDir().getPath());
        b.environment().put("LANG","C.UTF-8");
        b.environment().put("TERM","xterm-256color");
        b.redirectError(ProcessBuilder.Redirect.to(new File("/dev/null")));
        java.lang.Process p = b.start();
        try {
            p.getOutputStream().close();
            if (!p.waitFor(5, TimeUnit.SECONDS) || p.exitValue() != 0)
                throw new IOException("command failed");
            try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
                return r.readLine();
            }
        } finally {
            if (p.isAlive()) p.destroyForcibly();
        }
    }

    private String cli(String verb) throws Exception {
        return command(getApplicationInfo().nativeLibraryDir + "/libtrierarch-cli.so",verb,"slider");
    }

    private boolean stopped() throws Exception {
        return stopped("slider");
    }

    private boolean stopped(String profile) throws Exception {
        String line = command(getApplicationInfo().nativeLibraryDir + "/libtrierarch-cli.so",
                              "status", profile);
        if (line != null && line.matches(profile + "\\s+stopped(\\s.*)?")) return true;
        if (line != null && line.matches(profile + "\\s+running(\\s.*)?")) return false;
        throw new IOException("unknown session state");
    }

    private void prepare() throws Exception {
        if (file("config/profiles/slider.toml").isFile()) return;
        File dst = file("rm9s-usb");
        if (!dst.isDirectory() && !dst.mkdir()) throw new IOException("setup directory");
        for (String name : new String[]{"install.sh","session.sh","health.sh","audio.sh"}) {
            File f = new File(dst,name);
            if (f.exists()) continue;
            try (InputStream in = getAssets().open("tiro/" + name);
                 FileOutputStream out = new FileOutputStream(f)) {
                byte[] b = new byte[4096];
                for (int n; (n = in.read(b)) != -1;) out.write(b,0,n);
            }
        }
        if (!file("config/profiles/rm9s.toml").exists())
            command("/system/bin/sh","-ec","trierarch() { \"$TRIERARCH_NATIVE_LIB_DIR/libtrierarch-cli.so\" \"$@\"; }; . rm9s-usb/audio.sh");
        command("/system/bin/sh","rm9s-usb/install.sh");
    }

    private boolean unlocked() {
        return getSystemService(PowerManager.class).isInteractive()
            && !getSystemService(KeyguardManager.class).isKeyguardLocked();
    }

    private void message(String msg) {
        main.post(() -> { if (front != null) Toast.makeText(this,msg,Toast.LENGTH_SHORT).show(); });
    }

    @Override public void onActivityResumed(Activity a) {
        front = a;
        int seq = ++generation;
        long start = SystemClock.elapsedRealtime();
        a.getWindow().getDecorView().post(() -> worker.execute(() -> {
            if (!file("config/profiles/trierarch-arch-proot-hyprland.toml").isFile()) return;
            String stage = "profile setup";
            try {
                prepare();
                stage = "status";
                boolean cold = stopped();
                if (!cold && SystemClock.elapsedRealtime()-lastRun > 8000 && clearExited())
                    cold = stopped();
                if (front != a || generation != seq || !unlocked()) return;
                // A manually started PRoot trial owns the same Wayland display.
                // Preserve its current surface and never auto-start the trial.
                if (cold && file("config/profiles/tirolab.toml").isFile() && !stopped("tirolab")) {
                    Log.i(TAG, "Keeping active trial");
                    return;
                }
                if (front != a || generation != seq || !unlocked()) return;
                stage = cold ? "run" : "open";
                cli(stage);
                if (cold) {
                    lastRun = SystemClock.elapsedRealtime();
                    requested = true;
                    main.postDelayed(() -> {
                        if (seq == generation && front==a && a.hasWindowFocus())
                            a.getWindow().getInsetsController().hide(android.view.WindowInsets.Type.ime());
                    }, 400);
                }
                Log.i(TAG, stage+" requested ms "+(SystemClock.elapsedRealtime()-start));
            } catch (Exception e) {
                Log.w(TAG,stage+" failed: "+e.getClass().getSimpleName());
                message("Desktop "+stage+" failed");
            }
        }));
    }

    void idleExit(BroadcastReceiver.PendingResult pending) {
        if (!unlocked()) { pending.finish(); return; }
        Activity a = front;
        int seq = ++generation;
        long start = SystemClock.elapsedRealtime();
        // Hide only our own task. Window checks guard guest exit, not Android navigation.
        if (a != null && !a.isFinishing()) {
            boolean hidden = a.moveTaskToBack(true);
            Log.i(TAG, "background=" + hidden + " ms " + (SystemClock.elapsedRealtime()-start));
        }
        worker.execute(() -> {
            try {
                if (generation != seq || !unlocked()) return;
                if (a == null && !file("runtime/control").isFile()) return;
                boolean sent = listener(true);
                Log.i(TAG, sent ? "idle request sent" : "no listener");
                int observations = 25;
                for (int i=0; i<observations; i++) {
                    Thread.sleep(80);
                    // Once sent, finish observing shutdown before a queued ON can reopen it.
                    if (listener(false)) {
                        if (!sent) return;
                        // A transient client or failed window query can veto the first request.
                        // Retry once with the same guest checks, only while still backgrounded.
                        if (i == 18 && generation == seq && front == null && unlocked()
                                && listener(true)) {
                            Log.i(TAG,"idle retry sent");
                            observations = i + 1 + 25;
                        }
                        continue;
                    }
                    if (!stopped() && ((!sent && SystemClock.elapsedRealtime()-lastRun < 8000)
                                         || !clearExited())) continue;
                    Log.i(TAG,"idle exit ms "+(SystemClock.elapsedRealtime()-start));
                    return;
                }
                Log.i(TAG,"desktop still active after idle request");
            } catch (Exception e) {
                Log.w(TAG,"idle exit unavailable: "+e.getClass().getSimpleName());
            } finally { pending.finish(); }
        });
    }
    @Override public void onActivityPaused(Activity a) { if (front==a) front=null; }
    @Override public void onActivityCreated(Activity a, Bundle b) {}
    @Override public void onActivityPostCreated(Activity a, Bundle b) { new PhoneKeys(a); }
    @Override public void onActivityStarted(Activity a) {}
    @Override public void onActivityStopped(Activity a) {}
    @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
    @Override public void onActivityDestroyed(Activity a) {}
}
