package com.android.settings.applications.appinfo;

import android.Manifest;
import android.app.Activity;
import android.app.AppOpsManager;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Process;
import android.os.UserHandle;
import android.widget.Toast;

import androidx.preference.Preference;
import androidx.preference.PreferenceScreen;

import com.android.settings.R;

/** Shortcuts for the currently displayed app. PermissionController owns all decisions. */
final class OwnerPrivacy {
    static void refresh(Activity activity, PreferenceScreen screen, ApplicationInfo entry) {
        if (screen == null) return;
        Preference contacts = screen.findPreference("tiro_owner_contacts");
        Preference media = screen.findPreference("tiro_owner_media");
        Preference files = screen.findPreference("tiro_owner_all_files");
        if (contacts == null || media == null || files == null) return;
        hide(contacts);
        hide(media);
        hide(files);
        files.setSelectable(false);
        if (activity == null || entry == null) return;
        PackageManager pm = activity.getPackageManager();
        OwnerGrantSummary grants = snapshot(pm, entry);
        bind(activity, entry, contacts, true, grants);
        bind(activity, entry, media, false, grants);
        if (grants == OwnerGrantSummary.NONE) return;
        OwnerGrantSummary.State warning = allFiles(activity, entry, grants);
        if (warning != OwnerGrantSummary.State.HIDDEN) {
            files.setSummary(warning == OwnerGrantSummary.State.ALL_FILES
                    ? R.string.tiro_owner_all_files_allowed : R.string.tiro_owner_all_files_unknown);
            files.setVisible(true);
        }
    }

    private static OwnerGrantSummary.State allFiles(Activity activity, ApplicationInfo entry,
            OwnerGrantSummary grants) {
        // Check the displayed app, never Settings itself. Do not note an op or load usage history.
        try {
            AppOpsManager ops = activity.getSystemService(AppOpsManager.class);
            if (ops != null) {
                return grants.allFiles(ops.checkOpNoThrow(AppOpsManager.OPSTR_MANAGE_EXTERNAL_STORAGE,
                        entry.uid, entry.packageName));
            }
        } catch (RuntimeException unavailable) {
            // A service failure must not hide the ordinary permission shortcuts.
        }
        return OwnerGrantSummary.State.UNKNOWN;
    }

    private static void hide(Preference row) {
        row.setVisible(false);
        row.setSummary(null);
        row.setOnPreferenceClickListener(null);
    }

    private static OwnerGrantSummary snapshot(PackageManager pm, ApplicationInfo entry) {
        if (!UserHandle.SYSTEM.equals(Process.myUserHandle())
                || entry.uid < Process.FIRST_APPLICATION_UID || entry.uid > Process.LAST_APPLICATION_UID
                || entry.packageName == null) return OwnerGrantSummary.NONE;
        try {
            // Avoid using App info's cached MATCH_ANY_USER or archived package record.
            PackageInfo pkg = pm.getPackageInfo(entry.packageName, PackageManager.GET_PERMISSIONS);
            ApplicationInfo app = pkg.applicationInfo;
            if (app == null || app.uid != entry.uid || !entry.packageName.equals(pkg.packageName)
                    || !OwnerGrantSummary.eligible(app.uid, app.flags, app.isInstantApp(),
                            pkg.sharedUserId != null, pkg.packageName, pm.getPackagesForUid(app.uid))) {
                return OwnerGrantSummary.NONE;
            }
            return OwnerGrantSummary.from(app.targetSdkVersion, pkg.requestedPermissions,
                    pkg.requestedPermissionsFlags);
        } catch (PackageManager.NameNotFoundException | SecurityException unavailable) {
            return OwnerGrantSummary.NONE;
        }
    }

    private static void bind(Activity activity, ApplicationInfo entry, Preference row,
            boolean contacts, OwnerGrantSummary grants) {
        OwnerGrantSummary.State state = contacts ? grants.contacts : grants.media;
        int summary;
        switch (state) {
            case READ: summary = R.string.tiro_owner_read; break;
            case WRITE: summary = R.string.tiro_owner_write; break;
            case BOTH: summary = R.string.tiro_owner_both; break;
            case DENIED:
                summary = contacts ? R.string.tiro_owner_denied : R.string.tiro_owner_media_denied;
                break;
            case SELECTED: summary = R.string.tiro_owner_selected; break;
            case CHECK_MEDIA: summary = R.string.tiro_owner_check_media; break;
            default: return;
        }
        String text = activity.getString(summary);
        if (contacts) {
            if (grants.warnContactWrite) {
                text = activity.getString(R.string.tiro_owner_contact_write, text);
            }
            if (grants.warnContactRead) {
                text = activity.getString(R.string.tiro_owner_contact_accounts, text);
            }
        } else {
            if (grants.warnMediaLocation) {
                text = activity.getString(R.string.tiro_owner_media_location, text);
            }
            if (grants.reviewSelection) {
                text = activity.getString(R.string.tiro_owner_review_selection, text);
            }
        }
        row.setSummary(text);
        row.setOnPreferenceClickListener(pref -> {
            PackageManager pm = activity.getPackageManager();
            OwnerGrantSummary latest = snapshot(pm, entry);
            try {
                String controller = pm.getPermissionControllerPackageName();
                if (controller != null && !controller.isEmpty()
                        && (contacts ? latest.contacts : latest.media) != OwnerGrantSummary.State.HIDDEN) {
                    Intent intent = new Intent(Intent.ACTION_MANAGE_APP_PERMISSION)
                            .setPackage(controller)
                            .putExtra(Intent.EXTRA_PACKAGE_NAME, entry.packageName)
                            .putExtra(Intent.EXTRA_USER, Process.myUserHandle())
                            .putExtra(Intent.EXTRA_PERMISSION_GROUP_NAME, contacts
                                    ? Manifest.permission_group.CONTACTS
                                    : Manifest.permission_group.READ_MEDIA_VISUAL);
                    activity.startActivity(intent);
                    return true;
                }
            } catch (ActivityNotFoundException | SecurityException unavailable) {
                // Never send this intent to an unpinned handler.
            }
            hide(pref);
            Toast.makeText(activity, R.string.tiro_owner_unavailable, Toast.LENGTH_SHORT).show();
            return true;
        });
        row.setVisible(true);
    }
}
