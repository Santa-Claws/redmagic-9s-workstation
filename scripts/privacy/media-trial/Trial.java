package org.redmagicworkstation.media;

import android.app.Activity;
import android.os.Build;
import android.os.Bundle;
import android.os.Process;
import android.os.UserHandle;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

abstract class Trial extends Activity {
    private Button button;
    private TextView status;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        status = new TextView(this);
        button = new Button(this);
        layout.addView(status);
        layout.addView(button);
        setContentView(layout);
        stop("Requires fresh Android 16 AOSP emulator Owner. Reset snapshot.");
        if (state == null && Build.VERSION.SDK_INT == 36 && Build.HARDWARE.equals("ranchu")
                && Process.myUserHandle().equals(UserHandle.getUserHandleForUid(10000))) {
            status.setText("Disposable offline emulator with empty gallery only.");
            ready();
        }
    }

    abstract void ready();

    interface Action { void run() throws Exception; }

    void offer(String label, Action action) {
        button.setText(label);
        button.setEnabled(true);
        button.setOnClickListener(view -> {
            stop("Checking…");
            try {
                action.run();
            } catch (Exception e) {
                stop("Stopped. Restore clean snapshot.");
            }
        });
    }

    void stop(String message) {
        button.setEnabled(false);
        status.setText(message);
    }

    static void require(boolean condition) {
        if (!condition) throw new IllegalStateException();
    }
}
