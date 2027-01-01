#!/usr/bin/env python3
"""Hide the Owner link unless both the library and the explicit UI target are trusted."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check
from wiring_settings import CONTROLLER


def transform(frozen, before):
    after = before.copy()
    data = before[CONTROLLER]
    check(sha256(data).hexdigest() == "9f76062c2f8ab8b8a5587564cd988c0599f57b44e5cb8c437acdd9ed6a0836d3", "Owner UI source changed")
    old = b'''        var target = settingsIntent().resolveActivityInfo(mContext.getPackageManager(),
                android.content.pm.PackageManager.MATCH_SYSTEM_ONLY);
        return target != null && target.exported && target.applicationInfo.isSystemApp()
'''
    check(data.count(old) == 1, CONTROLLER)
    after[CONTROLLER] = data.replace(old, b'''        if (!com.android.internal.gmscompat.GmsCompatLib.isTrusted(mContext)) {
            return DISABLED_FOR_USER;
        }
        var target = settingsIntent().resolveActivityInfo(mContext.getPackageManager(),
                android.content.pm.PackageManager.MATCH_SYSTEM_ONLY);
        return target != null && target.exported && target.enabled
                && target.targetActivity == null
                && GmsCompatApp.PKG_NAME.equals(target.packageName)
                && (GmsCompatApp.PKG_NAME + ".MainActivity").equals(target.name)
                && "app.grapheneos.gmscompat.SHOW_UI".equals(target.permission)
                && target.applicationInfo != null && target.applicationInfo.enabled
                && target.applicationInfo.isSystemApp() && !target.applicationInfo.isUpdatedSystemApp()
                && GmsCompatApp.PKG_NAME.equals(target.applicationInfo.packageName)
''')
    return after


if __name__ == "__main__":
    run_stage(transform, __doc__)
