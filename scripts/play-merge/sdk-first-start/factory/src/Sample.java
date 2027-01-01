// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.launchorder;

import android.app.Activity;
import android.app.AppComponentFactory;
import android.app.Application;
import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.util.Log;

/** No extras, URIs or class names are recorded. All samples concern this process only. */
public final class Sample extends Application {
    private static void event(String label) {
        Log.i("TIRO_ORDER", label);
    }

    private static void state(String label, ApplicationInfo info) {
        if (info == null || !"org.redmagicworkstation.launchorder".equals(info.packageName)) {
            event(label + "_UNKNOWN");
            return;
        }
        event(label + ((info.flags & ApplicationInfo.FLAG_STOPPED) != 0 ? "_STOPPED" : "_RUNNING"));
    }

    public static final class Factory extends AppComponentFactory {
        public Factory() {
            event("FACTORY");
        }

        @Override public ClassLoader instantiateClassLoader(ClassLoader parent, ApplicationInfo app) {
            state("LOADER", app);
            return super.instantiateClassLoader(parent, app);
        }

        @Override public Application instantiateApplication(ClassLoader cl, String name)
                throws InstantiationException, IllegalAccessException, ClassNotFoundException {
            event("NEW");
            return super.instantiateApplication(cl, name);
        }
    }

    public Sample() {
        event("CONSTRUCTOR");
    }

    @Override protected void attachBaseContext(Context base) {
        super.attachBaseContext(base);
        state("ATTACHED", getApplicationInfo());
    }

    public static final class Startup extends ContentProvider {
        @Override public boolean onCreate() {
            state("PROVIDER", getContext().getApplicationInfo());
            return true;
        }
        @Override public Cursor query(Uri u, String[] p, String s, String[] a, String o) { return null; }
        @Override public String getType(Uri u) { return null; }
        @Override public Uri insert(Uri u, ContentValues v) { return null; }
        @Override public int delete(Uri u, String s, String[] a) { return 0; }
        @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
    }

    @Override public void onCreate() {
        super.onCreate();
        state("APP", getApplicationInfo());
    }

    public static final class Probe extends Activity {
        @Override protected void onCreate(Bundle saved) {
            super.onCreate(saved);
            state("ACTIVITY", getApplicationInfo());
            try {
                state("PM", getPackageManager().getApplicationInfo(getPackageName(),
                        PackageManager.ApplicationInfoFlags.of(0)));
            } catch (PackageManager.NameNotFoundException | RuntimeException unavailable) {
                event("PM_UNKNOWN");
            }
            finish();
        }
    }
}
