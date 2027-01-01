package org.redmagicworkstation.media;

import android.content.ClipData;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.provider.MediaStore;

import java.io.InputStream;

public final class Consumer extends Trial {
    private static final String SYSTEM = "com.android.providers.media.module";
    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    private boolean waiting;

    @Override void ready() {
        offer("Pick the green plus or cancel", () -> {
            Intent pick = new Intent(MediaStore.ACTION_PICK_IMAGES)
                    .setPackage(SYSTEM).setType("image/png");
            ResolveInfo target = getPackageManager().resolveActivity(pick,
                    PackageManager.MATCH_SYSTEM_ONLY | PackageManager.MATCH_DEFAULT_ONLY);
            require(target != null && SYSTEM.equals(target.activityInfo.packageName));
            pick.setClassName(SYSTEM, target.activityInfo.name);
            startActivityForResult(pick, 1);
            waiting = true;
        });
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (!waiting || request != 1) {
            stop("Unexpected result. Stop.");
            return;
        }
        waiting = false;
        if (result == RESULT_CANCELED) {
            stop("Cancelled. No image opened.");
            return;
        }
        try {
            require(result == RESULT_OK && data != null);
            Uri uri = data.getData();
            require(uri != null && Markers.localPicker(uri.toString()));
            ClipData clip = data.getClipData();
            // Legacy picker duplicates the selected URI as one ClipData item.
            if (clip != null) {
                require(clip.getItemCount() == 1);
                ClipData.Item item = clip.getItemAt(0);
                require(uri.equals(item.getUri()) && item.getIntent() == null
                        && item.getText() == null && item.getHtmlText() == null);
            }
            require((data.getFlags() & (READ | WRITE | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION)) == READ);
            int pid = android.os.Process.myPid(), uid = android.os.Process.myUid();
            require(checkUriPermission(uri, pid, uid, READ) == PackageManager.PERMISSION_GRANTED
                    && checkUriPermission(uri, pid, uid, WRITE) == PackageManager.PERMISSION_DENIED);
            try (InputStream input = getContentResolver().openInputStream(uri)) {
                require(Markers.GREEN.matches(input));
            }
            stop("Green plus verified. Single temporary read.");
        } catch (Exception e) {
            stop("Stopped. Unexpected result or marker.");
        }
    }
}
