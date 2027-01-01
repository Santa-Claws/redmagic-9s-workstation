// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.componenttrial;

import android.app.Activity;
import android.app.Service;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Process;
import android.widget.TextView;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Set;
import static android.content.pm.PackageManager.*;
import static org.redmagicworkstation.componenttrial.Projection.*;

public final class Run extends Activity {
    public static class Inert extends Service {
        @Override public final IBinder onBind(Intent intent) { return null; }
    }
    public static final class Slot0 extends Inert {}
    public static final class Slot1 extends Inert {}
    public static final class Slot2 extends Inert {}
    public static final class Slot3 extends Inert {}
    public static final class Slot4 extends Inert {}
    public static final class Slot5 extends Inert {}

    private volatile String status = "PENDING";
    private String phase = "HOLDER";

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        String action = getIntent().getAction();
        if (!(SELF + ".RUN").equals(action) && !(SELF + ".RESTORE").equals(action)) {
            finish();
            return;
        }
        TextView result = new TextView(this);
        result.setText("Checking inert services");
        setContentView(result);
        new Thread(() -> {
            try {
                status = test(action.equals(SELF + ".RESTORE"));
            } catch (Exception | LinkageError denied) {
                status = "FAIL_" + phase;
            }
            runOnUiThread(() -> {
                if (!isFinishing() && !isDestroyed()) result.setText("Component trial   " + status);
            });
        }).start();
    }

    private static final int FLAGS = GET_SERVICES | GET_PERMISSIONS | GET_SIGNING_CERTIFICATES;

    private Set<String> inventory(boolean includeDisabled) throws Exception {
        var pm = getPackageManager();
        int uid = Process.myUid();
        check(android.os.Build.VERSION.SDK_INT == 36 && SELF.equals(getPackageName())
                && uid >= Process.FIRST_APPLICATION_UID && uid <= Process.LAST_APPLICATION_UID);
        PackageInfo pkg = pm.getPackageInfo(SELF, FLAGS | (includeDisabled ? MATCH_DISABLED_COMPONENTS : 0));
        var app = pkg.applicationInfo;
        String[] names = pm.getPackagesForUid(uid);
        check(SELF.equals(pkg.packageName) && pkg.getLongVersionCode() == 1 && pkg.sharedUserId == null
                && names != null && names.length == 1 && SELF.equals(names[0])
                && app.uid == uid && app.enabled && SELF.equals(app.processName) && SELF.equals(app.packageName)
                && (app.flags & ApplicationInfo.FLAG_INSTALLED) != 0 && !app.isArchived && !pm.isInstantApp()
                && (app.flags & (ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
                    | ApplicationInfo.FLAG_SUSPENDED | ApplicationInfo.FLAG_DEBUGGABLE | ApplicationInfo.FLAG_TEST_ONLY)) == 0
                && (pkg.splitNames == null || pkg.splitNames.length == 0)
                && (pkg.requestedPermissions == null || pkg.requestedPermissions.length == 0)
                && !pkg.signingInfo.hasMultipleSigners() && pkg.signingInfo.getSigningCertificateHistory().length == 1
                && pm.checkSignatures("android", SELF) == SIGNATURE_NO_MATCH);
        var seen = new HashSet<String>();
        if (pkg.services != null) for (var service : pkg.services) {
            check(service.applicationInfo.uid == uid && SELF.equals(service.packageName)
                    && !service.exported && SELF.equals(service.processName)
                    && service.permission == null && seen.add(service.name));
        }
        return seen;
    }

    private int state() throws Exception {
        var all = inventory(true);
        var enabled = inventory(false);
        int disabled = 0;
        for (int i = 0; i < SOURCES.size(); i++) {
            String name = target(i);
            check(all.remove(name));
            int value = getPackageManager().getComponentEnabledSetting(new ComponentName(SELF, name));
            check(value == COMPONENT_ENABLED_STATE_DEFAULT || value == COMPONENT_ENABLED_STATE_DISABLED);
            if (value == COMPONENT_ENABLED_STATE_DISABLED) disabled++;
            check(enabled.remove(name) == (i != 0 && value == COMPONENT_ENABLED_STATE_DEFAULT));
        }
        check(all.isEmpty() && enabled.isEmpty() && (disabled == 0 || disabled == SOURCES.size()));
        return disabled;
    }

    private synchronized static String execute(Run activity, boolean restore) throws Exception {
        activity.phase = "BEFORE";
        int previous = activity.state();
        if (restore && previous == 0) return "DEFAULT";
        int desired = restore ? COMPONENT_ENABLED_STATE_DEFAULT : COMPONENT_ENABLED_STATE_DISABLED;
        var batch = new ArrayList<PackageManager.ComponentEnabledSetting>();
        for (int i = 0; i < SOURCES.size(); i++) {
            batch.add(new PackageManager.ComponentEnabledSetting(
                    new ComponentName(SELF, target(i)), desired, DONT_KILL_APP | SYNCHRONOUS));
        }
        activity.phase = "WRITE";
        activity.getPackageManager().setComponentEnabledSettings(batch);
        activity.phase = "AFTER";
        check(activity.state() == (restore ? 0 : SOURCES.size()));
        return restore ? "RESTORED" : previous == 0 ? "APPLIED" : "REPEATED";
    }

    private String test(boolean restore) throws Exception {
        verify(PinnedHolder.readSnapshot(this));
        return execute(this, restore);
    }

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter writer, String[] args) {
        writer.println(prefix + "COMPONENT_TRIAL " + status);
    }
}
