package org.redmagicworkstation.pixelshare;

import android.app.Activity;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.net.Uri;
import android.os.Bundle;
import android.os.Process;
import android.os.UserHandle;
import android.provider.MediaStore;
import android.view.WindowManager;
import android.widget.*;
import java.io.InputStream;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ShareActivity extends Activity {
    private static final String SYSTEM = "com.android.providers.media.module";
    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    private static final AtomicBoolean decoding = new AtomicBoolean();

    private boolean waiting;
    private ImageView preview;
    private Button next;
    private TextView status;

    private void offer(String text, String action, Runnable run) {
        status.setText(text);
        next.setText(action);
        next.setOnClickListener(v -> {
            if (isFinishing() || isDestroyed() || !hasWindowFocus() || !v.isEnabled()) return;
            v.setEnabled(false);
            try { run.run(); } catch (RuntimeException failed) { failed(); }
        });
        next.setEnabled(true);
    }

    private void failed() {
        preview.setImageDrawable(null);
        offer("Stopped. No original will be sent.", "Close", this::finish);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null || !Process.myUserHandle().equals(UserHandle.getUserHandleForUid(0))) {
            finish();
            return;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (20 * getResources().getDisplayMetrics().density);
        layout.setPadding(pad, pad, pad, pad);
        layout.setOnApplyWindowInsetsListener((view, insets) -> {
            Insets bars = insets.getInsets(android.view.WindowInsets.Type.systemBars()
                    | android.view.WindowInsets.Type.displayCutout());
            view.setPadding(pad + bars.left, pad + bars.top, pad + bars.right, pad + bars.bottom);
            return insets;
        });
        status = new TextView(this);
        preview = new ImageView(this);
        next = new Button(this);
        next.setFilterTouchesWhenObscured(true);
        layout.addView(status);
        layout.addView(preview, new LinearLayout.LayoutParams(-1, 0, 1));
        layout.addView(next);
        setContentView(layout);
        offer("Choose one local JPEG or PNG up to 12 MiB. Review a reduced copy before sharing. "
                + "Back cancels.", "Pick a photo", this::pick);
    }

    private void pick() {
        Intent intent = new Intent(MediaStore.ACTION_PICK_IMAGES).setPackage(SYSTEM).setType("image/*");
        ResolveInfo match = getPackageManager().resolveActivity(intent,
                PackageManager.MATCH_SYSTEM_ONLY | PackageManager.MATCH_DEFAULT_ONLY);
        if (match == null || !SYSTEM.equals(match.activityInfo.packageName)) {
            failed();
            return;
        }
        waiting = true;
        startActivityForResult(intent.setClassName(SYSTEM, match.activityInfo.name), 1);
    }

    static Uri selected(Intent result) {
        if (result == null || (result.getFlags() &
                (READ | WRITE | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION)) != READ) return null;
        Uri uri = result.getData();
        if (uri == null || !uri.toString().matches(
                "content://media/picker/0/com[.]android[.]providers[.]media[.]photopicker/media/[1-9][0-9]{0,18}"))
            return null;
        ClipData clip = result.getClipData();
        if (clip != null) {
            if (clip.getItemCount() != 1) return null;
            ClipData.Item item = clip.getItemAt(0);
            if (!uri.equals(item.getUri()) || item.getText() != null || item.getIntent() != null
                    || item.getHtmlText() != null) return null;
        }
        return uri;
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (!waiting || request != 1 || result != RESULT_OK || isFinishing()) {
            finish();
            return;
        }
        waiting = false;
        try {
            Uri uri = selected(data);
            int pid = Process.myPid(), uid = Process.myUid();
            if (uri == null || checkUriPermission(uri, pid, uid, READ) != PackageManager.PERMISSION_GRANTED
                    || checkUriPermission(uri, pid, uid, WRITE) != PackageManager.PERMISSION_DENIED
                    || !decoding.compareAndSet(false, true)) {
                failed();
                return;
            }
            status.setText("Preparing a copy…");
            new Thread(() -> prepare(uri)).start();
        } catch (RuntimeException e) {
            failed();
        }
    }

    private void prepare(Uri uri) {
        try {
            Bitmap source;
            try (InputStream input = getContentResolver().openInputStream(uri)) {
                source = Pixels.decode(input);
            }
            byte[] png;
            try { png = Pixels.encode(source); } finally { source.recycle(); }
            Bitmap view = BitmapFactory.decodeByteArray(png, 0, png.length);
            if (view == null) throw new IllegalStateException();
            runOnUiThread(() -> {
                if (isDestroyed() || isFinishing()) return;
                preview.setImageBitmap(view);
                offer("Review this copy. Visible details remain. The system sharesheet and recipient "
                        + "can keep copies. Back cancels.", "Share this PNG", () -> share(png));
            });
        } catch (Exception e) {
            runOnUiThread(() -> { if (!isDestroyed() && !isFinishing()) failed(); });
        } finally {
            decoding.set(false);
        }
    }

    static Intent outgoing(Uri copy) {
        Intent send = new Intent(Intent.ACTION_SEND).setType(CopyProvider.MIME)
                .putExtra(Intent.EXTRA_STREAM, copy).addFlags(READ);
        send.setClipData(new ClipData(null, new String[]{CopyProvider.MIME}, new ClipData.Item(copy)));
        return Intent.createChooser(send, null);
    }

    private void share(byte[] png) {
        Context app = getApplicationContext();
        Uri copy = CopyProvider.publish(app, png);
        try {
            startActivity(outgoing(copy));
        } catch (RuntimeException error) {
            CopyProvider.stop(app, copy);
            throw error;
        }
        preview.setImageDrawable(null);
        offer("Copy offered for up to two minutes. Stop prevents new reads here. It cannot recall "
                + "data already received.", "Stop sharing", () -> {
                    CopyProvider.stop(app, copy);
                    finish();
                });
    }
}
