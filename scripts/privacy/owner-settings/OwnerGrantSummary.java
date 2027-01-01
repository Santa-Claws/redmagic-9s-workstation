package com.android.settings.applications.appinfo;

import static android.Manifest.permission.ACCESS_MEDIA_LOCATION;
import static android.Manifest.permission.MANAGE_EXTERNAL_STORAGE;
import static android.Manifest.permission.READ_CONTACTS;
import static android.Manifest.permission.READ_MEDIA_IMAGES;
import static android.Manifest.permission.READ_MEDIA_VIDEO;
import static android.Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED;
import static android.Manifest.permission.WRITE_CONTACTS;
import static android.content.pm.PackageInfo.REQUESTED_PERMISSION_GRANTED;
import static android.content.pm.PackageInfo.REQUESTED_PERMISSION_IMPLICIT;

import android.app.AppOpsManager;
import android.content.pm.ApplicationInfo;
import android.os.Process;

import java.util.HashSet;

/** Summaries of reported grants only. No claim about accessible rows or selection size. */
final class OwnerGrantSummary {
    enum State { HIDDEN, DENIED, READ, WRITE, BOTH, SELECTED, CHECK_MEDIA, ALL_FILES, UNKNOWN }

    final State contacts;
    final State media;
    final boolean warnMediaLocation;
    final boolean warnContactWrite;
    final boolean warnContactRead;
    final boolean reviewSelection;

    private final boolean staticAllFiles;

    private OwnerGrantSummary(State contacts, State media, boolean staticAllFiles,
            boolean warnMediaLocation, boolean warnContactWrite, boolean warnContactRead,
            boolean reviewSelection) {
        this.contacts = contacts;
        this.media = media;
        this.staticAllFiles = staticAllFiles;
        this.warnMediaLocation = warnMediaLocation;
        this.warnContactWrite = warnContactWrite;
        this.warnContactRead = warnContactRead;
        this.reviewSelection = reviewSelection;
    }

    static final OwnerGrantSummary NONE =
            new OwnerGrantSummary(State.HIDDEN, State.HIDDEN, false, false, false, false, false);

    // Match Settings' AppStateAppOpsBridge.PermissionState.isPermissible for known modes.
    // An absent warning is never proof that access is restricted.
    State allFiles(int mode) {
        if (this == NONE) return State.HIDDEN;
        switch (mode) {
            case AppOpsManager.MODE_ALLOWED: return State.ALL_FILES;
            case AppOpsManager.MODE_DEFAULT: return staticAllFiles ? State.ALL_FILES : State.HIDDEN;
            case AppOpsManager.MODE_IGNORED: return State.HIDDEN;
            default: return State.UNKNOWN;
        }
    }

    static boolean eligible(int uid, int flags, boolean instant, boolean declaresSharedUid,
            String packageName, String[] uidPackages) {
        int mask = ApplicationInfo.FLAG_SYSTEM | ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
                | ApplicationInfo.FLAG_INSTALLED;
        return uid >= Process.FIRST_APPLICATION_UID && uid <= Process.LAST_APPLICATION_UID
                && (flags & mask) == ApplicationInfo.FLAG_INSTALLED && !instant && !declaresSharedUid
                && packageName != null && !packageName.isEmpty()
                && uidPackages != null && uidPackages.length == 1 && packageName.equals(uidPackages[0]);
    }

    static OwnerGrantSummary from(int target, String[] names, int[] flags) {
        if (target < 33 || names == null || flags == null || names.length != flags.length) {
            return NONE;
        }
        HashSet<String> requested = new HashSet<>();
        HashSet<String> granted = new HashSet<>();
        boolean selectedImplicit = false;
        for (int i = 0; i < names.length; i++) {
            if (names[i] == null || !requested.add(names[i])) return NONE;
            if ((flags[i] & REQUESTED_PERMISSION_GRANTED) != 0) granted.add(names[i]);
            if (READ_MEDIA_VISUAL_USER_SELECTED.equals(names[i])) {
                selectedImplicit = (flags[i] & REQUESTED_PERMISSION_IMPLICIT) != 0;
            }
        }

        State contacts = State.HIDDEN;
        if (requested.contains(READ_CONTACTS) || requested.contains(WRITE_CONTACTS)) {
            boolean read = granted.contains(READ_CONTACTS);
            boolean write = granted.contains(WRITE_CONTACTS);
            contacts = read ? (write ? State.BOTH : State.READ)
                    : (write ? State.WRITE : State.DENIED);
        }
        State media = State.HIDDEN;
        if (requested.contains(READ_MEDIA_IMAGES) || requested.contains(READ_MEDIA_VIDEO)) {
            if (granted.contains(READ_MEDIA_IMAGES) || granted.contains(READ_MEDIA_VIDEO)) {
                // Compatibility mode can make apparent broad grants temporary or partial.
                media = State.CHECK_MEDIA;
            } else if (granted.contains(READ_MEDIA_VISUAL_USER_SELECTED)) {
                media = State.SELECTED;
            } else {
                media = State.DENIED;
            }
        }
        // MediaProvider can also allow location via an implicit selected-media grant.
        // Only flag a risk for reported library access. No data delivery or picker URI checks.
        boolean locationRisk = (media == State.SELECTED || media == State.CHECK_MEDIA)
                && (granted.contains(ACCESS_MEDIA_LOCATION)
                        || (requested.contains(ACCESS_MEDIA_LOCATION) && selectedImplicit
                                && granted.contains(READ_MEDIA_VISUAL_USER_SELECTED)));
        // PermissionController can offer limited access for explicit requests on T or
        // either kind on U+. Only the controller knows whether the option is checked.
        boolean review = media != State.HIDDEN && granted.contains(READ_MEDIA_VISUAL_USER_SELECTED)
                && (target >= 34 || !selectedImplicit);
        return new OwnerGrantSummary(contacts, media, granted.contains(MANAGE_EXTERNAL_STORAGE),
                locationRisk, requested.contains(WRITE_CONTACTS) && !granted.contains(WRITE_CONTACTS),
                requested.contains(READ_CONTACTS), review);
    }
}
