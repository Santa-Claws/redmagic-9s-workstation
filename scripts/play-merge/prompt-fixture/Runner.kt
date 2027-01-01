package org.redmagicworkstation.promptfixture

import android.app.Activity
import android.app.Instrumentation
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageInstaller
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.os.Process
import android.os.SystemClock

// INSERT PREDICATES FROM Pending.kt.in

class Runner : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    private val report = Bundle()
    private var phase = "identity"

    override fun onStart() {
        val result = try {
            val ctx = targetContext
            check(ctx.packageName == "org.redmagicworkstation.promptfixture")
            check(ctx.applicationInfo.uid == Process.myUid())
            check(ctx.applicationInfo.flags and ApplicationInfo.FLAG_SYSTEM == 0)
            val pm = ctx.packageManager
            // Public SDK proxy only. These are checks on the installer, never grants.
            phase = "installer_authority"
            val authorized = listOf("android.permission.INSTALL_PACKAGES",
                    "android.permission.DELETE_PACKAGES").all { permission ->
                check(pm.checkPermission(permission, ctx.packageName) == PackageManager.PERMISSION_DENIED)
                pm.checkPermission(permission, INSTALLER) == PackageManager.PERMISSION_GRANTED
            }
            check(authorized)
            report.putString(phase, "proxy_pass")
            for (action in listOf("android.content.pm.action.CONFIRM_INSTALL",
                    "android.content.pm.action.CONFIRM_PRE_APPROVAL",
                    "android.content.pm.action.CONFIRM_DEVELOPER_VERIFICATION",
                    "android.intent.action.UNINSTALL_PACKAGE")) {
                phase = action.substringAfterLast('.')
                val remove = phase == "UNINSTALL_PACKAGE"
                val intent = Intent(action).setPackage(INSTALLER)
                if (remove) intent.data = Uri.fromParts("package", ctx.packageName, null)
                val flags = PackageManager.MATCH_SYSTEM_ONLY or PackageManager.MATCH_DEFAULT_ONLY
                val info = pm.queryIntentActivities(intent, flags).single().activityInfo
                val app = info.applicationInfo
                check(validHandler(remove, info.packageName, app.packageName, info.name,
                    info.targetActivity, info.enabled && app.enabled, info.exported,
                    authorityProxy = authorized,
                    system = app.flags and ApplicationInfo.FLAG_SYSTEM != 0))
                report.putString(phase, "pass")
            }
            session(pm.packageInstaller, ctx.packageName)
            Activity.RESULT_OK
        } catch (e: Exception) {
            report.putString("failed_at", phase)
            report.putString("exception_class", e.javaClass.simpleName)
            Activity.RESULT_CANCELED
        }
        finish(result, report)
    }

    private fun session(pi: PackageInstaller, own: String) {
        phase = "create"
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        params.setAppPackageName(own)
        val id = pi.createSession(params)
        try {
            phase = "ownership"
            val s = checkNotNull(pi.getSessionInfo(id))
            val uid = Process.myUid()
            val sameInstaller = s.installerPackageName == own
            val sameUser = s.user == Process.myUserHandle()
            check(id > 0 && id == s.sessionId && uid == s.installerUid && sameInstaller && sameUser)
            check(s.appPackageName == own && validTarget(own))
            phase = "reject_uncommitted"
            check(!s.isCommitted && !s.isSealed && !s.isPreApprovalRequested)
            // Simulate the expected role using this fixture's own identity. The
            // session still has to fail both state checks.
            for (pre in listOf(false, true)) {
                check(!validSession(id, s.sessionId, uid, s.installerUid, sameInstaller,
                    sameUser, pre, s.isPreApprovalRequested, s.isSealed, s.isCommitted,
                    s.appPackageName, own))
            }
            report.putString(phase, "pass")
        } finally {
            val previous = phase
            phase = "abandon"
            pi.abandonSession(id)
            val end = SystemClock.elapsedRealtime() + 5000
            while (pi.getSessionInfo(id) != null) {
                check(SystemClock.elapsedRealtime() < end)
                SystemClock.sleep(100)
            }
            report.putString(phase, "removed")
            phase = previous
        }
    }
}
