package com.android.settings.applications.appinfo;

import static android.Manifest.permission.*;
import static android.content.pm.ApplicationInfo.*;
import static com.android.settings.applications.appinfo.OwnerGrantSummary.State.*;

final class HostTest {
    static int count;

    static void check(OwnerGrantSummary.State contacts, OwnerGrantSummary.State media, int target,
            String[] names, int... flags) {
        OwnerGrantSummary result = OwnerGrantSummary.from(target, names, flags);
        if (result.contacts != contacts || result.media != media) throw new AssertionError(count);
        count++;
    }

    static void eligible(boolean expected, int uid, int flags, boolean instant, boolean shared,
            String... packages) {
        if (OwnerGrantSummary.eligible(uid, flags, instant, shared, "example.app", packages)
                != expected) throw new AssertionError(count);
        count++;
    }

    public static void main(String[] args) {
        String app = "example.app";
        int installed = FLAG_INSTALLED;
        eligible(true, 10000, installed, false, false, app);
        eligible(false, 110000, installed, false, false, app);
        eligible(false, 1000, installed, false, false, app);
        eligible(false, 10001, installed, true, false, app);
        eligible(false, 10001, installed, false, true, app);
        eligible(false, 10001, installed, false, false, app, "example.peer");
        eligible(false, 10001, installed, false, false, "example.peer");
        eligible(false, 10001, installed, false, false, (String[]) null);
        eligible(false, 10001, 0, false, false, app);
        eligible(false, 10001, installed | FLAG_SYSTEM, false, false, app);
        eligible(false, 10001, installed | FLAG_UPDATED_SYSTEM_APP, false, false, app);
        String[] all = {READ_CONTACTS, WRITE_CONTACTS, READ_MEDIA_IMAGES, READ_MEDIA_VIDEO,
                READ_MEDIA_VISUAL_USER_SELECTED};
        check(HIDDEN, HIDDEN, 32, all, 2, 2, 2, 2, 2);
        check(HIDDEN, HIDDEN, 36, null);
        check(HIDDEN, HIDDEN, 36, all, (int[]) null);
        check(HIDDEN, HIDDEN, 36, all, 0);
        check(HIDDEN, HIDDEN, 36, new String[]{READ_CONTACTS, null}, 2, 0);
        check(HIDDEN, HIDDEN, 36, new String[]{READ_CONTACTS, READ_CONTACTS}, 2, 0);
        check(HIDDEN, HIDDEN, 36, new String[]{CAMERA, READ_EXTERNAL_STORAGE}, 2, 2);
        check(HIDDEN, HIDDEN, 36, new String[]{READ_MEDIA_VISUAL_USER_SELECTED}, 2);
        check(READ, HIDDEN, 36, new String[]{READ_CONTACTS}, 2);
        check(WRITE, HIDDEN, 36, new String[]{WRITE_CONTACTS}, 2);
        check(HIDDEN, CHECK_MEDIA, 33, new String[]{READ_MEDIA_VIDEO}, 2);
        check(HIDDEN, SELECTED, 34, new String[]{READ_MEDIA_VISUAL_USER_SELECTED, READ_MEDIA_IMAGES}, 2, 0);
        check(DENIED, DENIED, 36, all, 0, 0, 0, 0, 4);
        check(READ, SELECTED, 36, all, 2, 0, 0, 0, 2);
        check(WRITE, CHECK_MEDIA, 36, all, 0, 2, 0, 2, 0);
        check(BOTH, CHECK_MEDIA, 36, all, 2, 2, 2, 2, 2);
        check(DENIED, CHECK_MEDIA, 36, all, 4, 0, 6, 0, 6);
        System.out.println(count + " grant summary cases passed");
    }
}
