package com.android.settings.applications.appinfo;

import static android.Manifest.permission.*;
import static android.content.pm.PackageInfo.REQUESTED_PERMISSION_GRANTED;

import com.android.settings.R;
import java.util.Arrays;
import java.util.Objects;

/** Exercise the real row binding on a reused screen with synthetic package snapshots. */
final class ContactTest {
    private static final int GRANTED = REQUESTED_PERMISSION_GRANTED;
    private static final int DENIED = 0;
    private static final int ABSENT = -1;
    private final FilesFixture ui = new FilesFixture();
    private int cases;

    private void check(int read, int write, boolean reverse) {
        String[] names = {GET_ACCOUNTS, READ_MEDIA_IMAGES, ACCESS_MEDIA_LOCATION, "", ""};
        int[] flags = {GRANTED, GRANTED, GRANTED, 0, 0};
        int n = 3;
        if (read != ABSENT) {
            names[n] = READ_CONTACTS;
            flags[n++] = read;
        }
        if (write != ABSENT) {
            names[n] = WRITE_CONTACTS;
            flags[n++] = write;
        }
        if (reverse) {
            String tmp = names[0];
            names[0] = names[n - 1];
            names[n - 1] = tmp;
            int old = flags[0];
            flags[0] = flags[n - 1];
            flags[n - 1] = old;
        }
        ui.info.requestedPermissions = Arrays.copyOf(names, n);
        ui.info.requestedPermissionsFlags = Arrays.copyOf(flags, n);
        FilesFixture.refresh(ui.activity, ui.screen, ui.entry);
        boolean show = read != ABSENT || write != ABSENT;
        int text = write == GRANTED
                ? (read == GRANTED ? R.string.tiro_owner_both : R.string.tiro_owner_write)
                : (read == GRANTED ? R.string.tiro_owner_read : R.string.tiro_owner_denied);
        String expected = show ? ui.activity.getString(text) : null;
        if (write == DENIED) {
            expected = ui.activity.getString(R.string.tiro_owner_contact_write, expected);
        }
        if (read != ABSENT) {
            expected = ui.activity.getString(R.string.tiro_owner_contact_accounts, expected);
        }
        String photos = ui.activity.getString(R.string.tiro_owner_media_location,
                ui.activity.getString(R.string.tiro_owner_check_media));
        if (ui.screen.contacts.visible != show
                || !Objects.equals(ui.screen.contacts.summary, expected)
                || !photos.equals(ui.screen.media.summary)) throw new AssertionError(cases);
        cases++;
    }

    public static void main(String[] args) {
        ContactTest test = new ContactTest();
        for (int read : new int[]{ABSENT, DENIED, GRANTED}) {
            for (int write : new int[]{ABSENT, DENIED, GRANTED}) {
                test.check(read, write, false);
                test.check(read, write, true);
            }
        }
        // Deny after a full grant, then drop the package entirely.
        test.check(DENIED, DENIED, false);
        // READ_CONTACTS alone can affect account visibility even without GET_ACCOUNTS.
        test.ui.info.requestedPermissions = new String[]{READ_CONTACTS};
        for (int read : new int[]{GRANTED, DENIED}) {
            test.ui.info.requestedPermissionsFlags = new int[]{read};
            FilesFixture.refresh(test.ui.activity, test.ui.screen, test.ui.entry);
            String base = test.ui.activity.getString(read == GRANTED
                    ? R.string.tiro_owner_read : R.string.tiro_owner_denied);
            if (!test.ui.activity.getString(R.string.tiro_owner_contact_accounts, base)
                    .equals(test.ui.screen.contacts.summary)) throw new AssertionError(test.cases);
            test.cases++;
        }
        test.ui.info.requestedPermissionsFlags = new int[0];
        FilesFixture.refresh(test.ui.activity, test.ui.screen, test.ui.entry);
        if (test.ui.screen.contacts.visible || test.ui.screen.contacts.summary != null)
            throw new AssertionError("stale contacts warning");
        System.out.println((test.cases + 1) + " contact summary and warning cases passed");
    }
}
