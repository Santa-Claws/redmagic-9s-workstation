// SPDX-License-Identifier: Apache-2.0
package android.app;

import android.app.ActivityThread.AppBindData;
import android.content.pm.ApplicationInfo;
import android.content.pm.IPackageManager;
import android.content.pm.PackageManager;
import android.os.Process;
import android.os.RemoteException;
import android.os.UserHandle;

/**
 * Review only. A match is local consistency, never a credential for another process.
 * No connection to the companion, release decision, or compatibility behavior here.
 */
final class OwnerBind {
    private OwnerBind() {}

    // Runs before any package queries. In particular, exclude all backup and instrumented starts.
    static boolean eligible(AppBindData data, ApplicationInfo loaded, int uid, int user,
            String process, String contextPackage, boolean initial) {
        return initial && user == UserHandle.USER_SYSTEM && data != null
                && !data.restrictedBackupMode && !data.persistent
                && !data.isSdkInSandbox && data.sdkSandboxClientAppPackage == null
                && data.sdkSandboxClientAppVolumeUuid == null
                && data.instrumentationName == null && data.instrumentationArgs == null
                && data.instrumentationWatcher == null && data.instrumentationUiAutomationConnection == null
                && data.debugMode == ApplicationThreadConstants.DEBUG_OFF
                && data.initProfilerInfo == null && !data.trackAllocation && !data.enableBinderTracking
                && process != null && process.equals(data.processName)
                && OwnerSnapshot.local(uid, process, data.appInfo, loaded)
                && data.appInfo.packageName.equals(contextPackage);
    }

    static boolean observed(IPackageManager pm, AppBindData data, ApplicationInfo loaded,
            int uid, String process) {
        if (pm == null || data == null || !OwnerSnapshot.local(uid, process, data.appInfo, loaded))
            return false;
        final String name = data.appInfo.packageName;
        try {
            // A filtered singleton isn't evidence of a sole owner. Ask for the UID name as
            // well and require the generated PackageInfo to have no legacy shared identity.
            if (!name.equals(pm.getNameForUid(uid))) return false;
            String[] packages = pm.getPackagesForUid(uid);
            if (packages == null || packages.length != 1 || !name.equals(packages[0])) return false;
            var pkg = pm.getPackageInfo(name, PackageManager.GET_SIGNING_CERTIFICATES,
                    UserHandle.USER_SYSTEM);
            return OwnerSnapshot.matches(uid, process, packages, data.appInfo, loaded, pkg);
        } catch (RemoteException | RuntimeException unavailable) {
            return false;
        }
    }

    static boolean review(AppBindData data, ContextImpl context) {
        try {
            ActivityThread thread = ActivityThread.currentActivityThread();
            if (thread == null || thread.mSystemThread || data == null || thread.mBoundApplication != data
                    || data.info == null || context == null || context.mPackageInfo != data.info) return false;
            int uid = Process.myUid();
            String process = Process.myProcessName();
            ApplicationInfo loaded = context.getApplicationInfo();
            return eligible(data, loaded, uid, context.getUserId(), process, context.getPackageName(),
                    thread.mInitialApplication == null)
                    && observed(ActivityThread.getPackageManager(), data, loaded, uid, process);
        } catch (RuntimeException unavailable) {
            return false;
        }
    }
}
