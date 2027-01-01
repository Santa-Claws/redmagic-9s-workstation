package org.redmagicworkstation.pickervm;

import android.content.*;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Process;
import android.os.SystemClock;
import java.io.InputStream;
import java.util.UUID;

public final class Receive extends Gate {
    static Uri incoming(Intent i) {
        need(Intent.ACTION_SEND.equals(i.getAction()) && "image/png".equals(i.getType())
                && i.getData() == null && i.getSelector() == null && (i.getFlags() & MASK) == READ
                && !i.hasExtra(Intent.EXTRA_TEXT) && !i.hasExtra(Intent.EXTRA_HTML_TEXT));
        ClipData clip = i.getClipData();
        need(clip != null && clip.getItemCount() == 1 && clip.getDescription().getMimeTypeCount() == 1
                && "image/png".equals(clip.getDescription().getMimeType(0)));
        ClipData.Item item = clip.getItemAt(0);
        Uri u = item.getUri();
        need(item.getIntent() == null && item.getText() == null && item.getHtmlText() == null
                && u != null && u.equals(i.getParcelableExtra(Intent.EXTRA_STREAM, Uri.class)));
        need(AUTH.equals(u.getAuthority()));
        UUID id = UUID.fromString(u.getLastPathSegment());
        need(id.version() == 4 && id.variant() == 2 && ("content://" + AUTH + "/" + id).equals(u.toString()));
        return u;
    }

    static Uri[] targets(long id) {
        need(id > 0);
        return new Uri[]{ContentUris.withAppendedId(COLLECTION, id),
                Uri.parse("content://media/picker/0/com.android.providers.media.photopicker/media/" + id)};
    }

    static void probe(Gate ctx, Arm.Session session) {
        int pid = Process.myPid(), uid = Process.myUid();
        for (long id : session.ids) {
            for (Uri u : targets(id)) {
                boolean denied = ctx.checkUriPermission(u, pid, uid, READ) == PackageManager.PERMISSION_DENIED
                        && ctx.checkUriPermission(u, pid, uid, WRITE) == PackageManager.PERMISSION_DENIED;
                need(Probe.attempt(denied, () -> ctx.getContentResolver().openFileDescriptor(u, "r"))
                        == Probe.Result.DENIED);
            }
        }
    }

    @Override void begin() throws Exception {
        Arm.Session session = Arm.active;
        need(session != null);
        session.consume(SystemClock.elapsedRealtime());
        Uri u = incoming(getIntent());
        int pid = Process.myPid(), uid = Process.myUid();
        need(checkUriPermission(u, pid, uid, READ) == PackageManager.PERMISSION_GRANTED
                && checkUriPermission(u, pid, uid, WRITE) == PackageManager.PERMISSION_DENIED);
        probe(this, session);
        try (InputStream in = getContentResolver().openInputStream(u)) {
            Sample.verify(in);
        }
        probe(this, session);
        need(SystemClock.elapsedRealtime() < session.deadline);
        session.verified = true;
        show("PNG_VERIFIED", "Return, then tap Stop sharing", this::finish);
    }
}
