package org.redmagicworkstation.contactpicker;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private TextView status;
    private Button pick;
    private int index;
    private long first;
    private boolean waiting;
    private boolean ended;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        status = new TextView(this);
        if (state != null || !Access.lab(this)) {
            setContentView(status);
            end("Inactive. Requires a fresh disposable lab run.");
            return;
        }
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(24 * getResources().getDisplayMetrics().density);
        page.setPadding(pad, pad, pad, pad);
        TextView text = new TextView(this);
        text.setText("Offline disposable emulator only. Confirm this is an empty lab with only "
                + "the two synthetic phone entries. Close this app if unsure.");
        page.addView(text);
        pick = new Button(this);
        pick.setText("Confirm synthetic lab and pick Alpha");
        pick.setFilterTouchesWhenObscured(true);
        pick.setOnClickListener(v -> {
            if (ended || waiting || !pick.isEnabled()) return;
            pick.setEnabled(false);
            waiting = true;
            status.setText("");
            startActivityForResult(new Intent(this, PickerActivity.class)
                    .putExtra(PickerActivity.INDEX, index), 1);
        });
        page.addView(pick);
        page.addView(status);
        setContentView(page);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        if (ended || !waiting || request != 1) return;
        waiting = false;
        if (result != RESULT_OK || data == null) {
            end(result == RESULT_CANCELED ? "Cancelled or interrupted." : "Inconclusive. Check failed.");
            return;
        }
        long start = data.getLongExtra(PickerActivity.START, -1);
        int current = index;
        long wait = Trial.TIMEOUT_MS - (SystemClock.elapsedRealtime() - start);
        if (start < 0 || wait <= 0 || wait > Trial.TIMEOUT_MS) {
            end("Inconclusive. Missing result or timeout.");
            return;
        }
        status.setText("Checking grant expiry…");
        status.postDelayed(() -> {
            if (!ended && index == current) end("Inconclusive. Expiry timeout.");
        }, wait);
        Access access = new Access(this);
        new Thread(() -> {
            try {
                long elapsed = Trial.expiry(access, current, start);
                runOnUiThread(() -> {
                    if (ended || isDestroyed() || isFinishing() || index != current) return;
                    if (elapsed < 0) end("Inconclusive. Expiry check failed.");
                    else if (current == 0) {
                        first = elapsed;
                        index = 1;
                        status.setText("Alpha check complete. Reverse the selection.");
                        pick.setText("Pick Beta");
                        pick.setEnabled(true);
                    } else {
                        end("Both checks passed. Denial observed within " + first
                                + " ms and " + elapsed + " ms of finish.");
                    }
                });
            } catch (RuntimeException ignored) {
                runOnUiThread(() -> end("Inconclusive. Access check failed."));
            }
        }).start();
    }

    private void end(String message) {
        if (ended || isDestroyed() || isFinishing()) return;
        ended = true;
        if (pick != null) pick.setEnabled(false);
        status.setText(message);
    }
}
