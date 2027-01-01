// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.content.pm.ApplicationInfo;
import android.os.Bundle;
import android.os.Parcel;
import android.os.Process;
import android.os.UserHandle;

/** Synthetic app metadata only. Runs inside a disposable Android 16 ARM64 guest. */
public final class StartupProbe {
    private static final String CORE = "com.google.android.gms";
    private static final String DIR = "/data/app/~~AAAAAAAAAAAAAAAAAAAAAA==/"
            + CORE + "-BBBBBBBBBBBBBBBBBBBBBB==/";
    private static final String KEY = "tiro.review.launch.1";
    private static final long BUILD = 264032035;
    private static final String[] NAMES = {
        "AdsDynamite_installtime", "CronetDynamite_installtime", "DynamiteLoader_installtime",
        "DynamiteModulesA_installtime", "DynamiteModulesC_installtime",
        "GoogleCertificates_installtime", "MapsDynamite_installtime",
        "MeasurementDynamite_installtime", "config.en", "config.xxhdpi",
        "maps_core_dynamite_ondemand"
    };

    private static void require(boolean ok, int mode, String stage) {
        if (!ok) throw new AssertionError("case " + mode + " at " + stage);
    }

    private static ApplicationInfo app(int uid, boolean stopped) {
        var a = new ApplicationInfo();
        a.uid = uid;
        a.packageName = a.processName = CORE;
        a.className = "co.g.App";
        a.appComponentFactory = CORE + ".chimera.GmsAppComponentFactory";
        a.targetSdkVersion = 37;
        a.setVersionCode(BUILD);
        a.enabled = true;
        a.flags = ApplicationInfo.FLAG_INSTALLED | ApplicationInfo.FLAG_HAS_CODE
                | (stopped ? ApplicationInfo.FLAG_STOPPED : 0);
        a.primaryCpuAbi = "arm64-v8a";
        a.sourceDir = a.publicSourceDir = DIR + "base.apk";
        a.splitNames = NAMES.clone();
        a.splitSourceDirs = new String[NAMES.length];
        for (int i = 0; i < NAMES.length; i++) {
            a.splitSourceDirs[i] = DIR + "split_" + NAMES[i] + ".apk";
        }
        a.splitPublicSourceDirs = a.splitSourceDirs.clone();
        return a;
    }

    // Cross a byte boundary, including the lazy Bundle representation. No Binder handles.
    private static Parcel copy(Parcel out) {
        byte[] bytes = out.marshall();
        Parcel in = Parcel.obtain();
        in.unmarshall(bytes, 0, bytes.length);
        in.setDataPosition(0);
        return in;
    }

    private static ApplicationInfo transport(ApplicationInfo a, int mode) {
        final Parcel out = Parcel.obtain();
        try {
            a.writeToParcel(out, 0);
            final Parcel in = copy(out);
            try {
                var result = ApplicationInfo.CREATOR.createFromParcel(in);
                require(in.dataAvail() == 0, mode, "trailing app data");
                return result;
            } finally {
                in.recycle();
            }
        } finally {
            out.recycle();
        }
    }

    private static Bundle reply(int uid, long stamp, int mode, boolean second) {
        var item = new Bundle();
        item.putInt("uid", uid);
        item.putString("name", CORE);
        item.putString("base", DIR + "base.apk");
        item.putLong("version", BUILD);
        item.putLong("updated", stamp);
        if (second && mode == 5) item.putString("unexpected", "extra");
        if (second && mode == 6) item.remove("uid");
        var args = new Bundle();
        args.putBundle(KEY, item);
        final Parcel out = Parcel.obtain();
        try {
            out.writeBundle(args);
            final Parcel in = copy(out);
            try {
                Bundle result = in.readBundle(null);
                require(in.dataAvail() == 0, mode, "trailing launch data");
                return result;
            } finally {
                in.recycle();
            }
        } finally {
            out.recycle();
        }
    }

    private static void exercise(int mode, int uid) {
        ActivityThread.AppBindData d = new ActivityThread.AppBindData();
        d.appInfo = transport(app(uid, mode != 0), mode);
        d.processName = CORE;
        d.debugMode = ApplicationThreadConstants.DEBUG_OFF;
        if (mode == 2) d.appInfo.flags |= ApplicationInfo.FLAG_SYSTEM;
        if (mode == 3) d.restrictedBackupMode = true;
        EarlyLaunch early = EarlyLaunch.capture(d, uid, 0, CORE, true);
        boolean rejected = mode == 2 || mode == 3;
        require((early == null) == rejected, mode, "capture");
        Bundle first = reply(mode == 4 ? uid + 1 : uid, 30, mode, false);
        OwnerObservation start = OwnerObservation.begin(early, first, d.appInfo, uid, CORE);
        PreparedLaunch pending = PreparedLaunch.begin(start, CORE);
        if (rejected || mode == 4) {
            require(start == null && pending == null, mode, "first reply");
            return;
        }
        require(pending != null, mode, "pending");
        ApplicationInfo loaded = transport(d.appInfo, mode);
        require(loaded.splitNames != d.appInfo.splitNames, mode, "aliased splits");
        if (mode == 7) loaded.flags ^= ApplicationInfo.FLAG_STOPPED;
        if (mode == 8) loaded.appComponentFactory = "other.Factory";
        if (mode == 9) loaded.splitSourceDirs[0] = DIR + "wrong.apk";
        Bundle second = reply(uid, mode == 10 ? 32 : 30, mode, true);
        pending.prepare(second, d, loaded, uid, 0, CORE, true);
        if (mode == 11) pending.prepare(second, d, loaded, uid, 0, CORE, true);
        if (mode == 12) second.getBundle(KEY).putLong("updated", 33);
        if (mode == 13) d.appInfo.setVersionCode(BUILD + 1);
        if (mode == 14) loaded.splitNames[2] = "unexpected";
        var policy = pending.take(second, d, loaded, uid, mode == 15 ? 10 : 0, CORE, true);
        require((policy != null) == (mode < 2), mode, "take");
        if (policy != null) {
            require(policy.same(uid, CORE, loaded.sourceDir, BUILD, 30), mode, "generation");
            require(!policy.same(uid, CORE, loaded.sourceDir, BUILD, 31), mode, "stale generation");
        }
        require(pending.take(second, d, loaded, uid, 0, CORE, true) == null, mode, "replay");
    }

    public static void main(String[] args) {
        int uid = Process.myUid();
        require(uid == 10000 && UserHandle.myUserId() == 0, -1, "guest user");
        require(StartupProbe.class.getClassLoader() == ApplicationInfo.class.getClassLoader(),
                -1, "boot class loader");
        for (int mode = 0; mode < 16; mode++) exercise(mode, uid);
        System.out.println("TIRO_STARTUP_OK cases=16");
    }
}
