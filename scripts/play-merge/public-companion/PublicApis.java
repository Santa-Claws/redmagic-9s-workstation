package app.grapheneos.gmscompat;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Handler;

final class PublicApis {
    private PublicApis() {}

    static Handler mainHandler(Context context) {
        return new Handler(context.getMainLooper());
    }

    static long selfVersion(Context context) {
        String name = context.getPackageName();
        try {
            PackageInfo info = context.getPackageManager().getPackageInfo(name, 0);
            if (info == null || !name.equals(info.packageName) || info.applicationInfo == null ||
                    info.applicationInfo.uid != android.os.Process.myUid()) {
                throw new IllegalStateException("inconsistent self package");
            }
            return info.getLongVersionCode();
        } catch (PackageManager.NameNotFoundException e) {
            throw new IllegalStateException("missing self package", e);
        }
    }
}
