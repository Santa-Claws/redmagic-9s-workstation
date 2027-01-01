package org.redmagicworkstation.pixelshare;

import android.app.Activity;
import android.content.*;
import android.content.pm.*;
import android.graphics.*;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import android.os.UserHandle;
import android.provider.MediaStore;
import android.view.WindowManager;
import android.widget.*;
import android.window.OnBackInvokedDispatcher;
import java.io.InputStream;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ShareActivity extends Activity {
    private static final String SYSTEM = "com.android.providers.media.module";
    private static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    private static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    private static final AtomicBoolean decoding = new AtomicBoolean();

    private final Handler timer = new Handler(Looper.getMainLooper());
    private boolean waiting;
    private Uri offered;
    private long deadline;
    private ImageView preview;
    private Button next;
    private TextView status;

    // Limit the review as well as publication. The provider independently checks
    // elapsed time at each read, even when this UI timer is delayed by sleep.
    private void arm() {
        timer.removeCallbacksAndMessages(null);
        deadline = SystemClock.elapsedRealtime() + CopyProvider.TTL;
        timer.postDelayed(this::finish, CopyProvider.TTL);
    }

    private boolean ended() {
        if (isFinishing() || isDestroyed()) return true;
        if ((deadline != 0 && SystemClock.elapsedRealtime() >= deadline)
                || (offered != null && CopyProvider.size(offered) < 0)) {
            finish();
            return true;
        }
        return false;
    }

    private void release() {
        timer.removeCallbacksAndMessages(null);
        if (offered != null) CopyProvider.stop(getApplicationContext(), offered);
        offered = null;
        waiting = false;
        if (next != null) next.setOnClickListener(null);
        if (preview != null) preview.setImageDrawable(null);
    }

    @Override public void finish() {
        release();
        super.finish();
    }

    @Override protected void onDestroy() {
        release(); // includes configuration changes without finish()
        super.onDestroy();
    }

    @Override protected void onResume() {
        super.onResume();
        ended();
    }

    private void offer(String text, String action, Runnable run) {
        status.setText(text);
        next.setText(action);
        next.setOnClickListener(v -> {
            if (ended() || !hasWindowFocus() || !v.isEnabled()) return;
            v.setEnabled(false);
            try { run.run(); } catch (RuntimeException failed) { failed(); }
        });
        next.setEnabled(true);
    }

    private void failed() {
        release();
        arm();
        offer("Stopped. No original will be sent.", "Close", this::finish);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null || !Process.myUserHandle().equals(UserHandle.getUserHandleForUid(0))) {
            finish();
            return;
        }
        // System Back can otherwise send a launcher root into the background.
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::finish);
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
        // Picker filters are advisory. The URI and decoded image are verified separately.
        Intent intent = new Intent(MediaStore.ACTION_PICK_IMAGES).setPackage(SYSTEM).setType("image/*")
                .putExtra(Intent.EXTRA_LOCAL_ONLY, true)
                .putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/jpeg", "image/png"});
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
                    || checkUriPermission(uri, pid, uid, WRITE) != PackageManager.PERMISSION_DENIED) {
                failed();
                return;
            }
            arm();
            status.setText("Preparing a copy…");
            Thread worker = new Thread(() -> prepare(uri));
            if (!decoding.compareAndSet(false, true)) {
                failed();
                return;
            }
            try {
                worker.start();
            } catch (RuntimeException error) {
                decoding.set(false);
                throw error;
            }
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
            runOnUiThread(() -> review(view, png));
        } catch (Exception e) {
            runOnUiThread(() -> { if (!ended()) failed(); });
        } finally {
            decoding.set(false);
        }
    }

    void review(Bitmap view, byte[] png) {
        if (ended()) {
            view.recycle(); // never handed to a View
            return;
        }
        arm();
        preview.setImageBitmap(view);
        offer("Review this " + view.getWidth() + " × " + view.getHeight()
                + " copy. Visible details remain. The sharesheet and recipient can keep copies. "
                + "Back cancels. Review expires in two minutes.", "Share this PNG", () -> share(png));
    }

    static Intent outgoing(Uri copy) {
        Intent send = new Intent(Intent.ACTION_SEND).setType(CopyProvider.MIME)
                .putExtra(Intent.EXTRA_STREAM, copy).addFlags(READ);
        send.setClipData(new ClipData(null, new String[]{CopyProvider.MIME}, new ClipData.Item(copy)));
        return Intent.createChooser(send, null);
    }

    private void share(byte[] png) {
        offered = CopyProvider.publish(getApplicationContext(), png);
        arm();
        preview.setImageDrawable(null);
        offer("Access lasts up to two minutes. Return here and tap Stop or Back to end it "
                + "sooner. Saved copies remain.", "Stop sharing", this::finish);
        startActivity(outgoing(offered));
    }
}
