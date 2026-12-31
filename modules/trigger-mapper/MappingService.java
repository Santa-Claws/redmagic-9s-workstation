package org.redmagicworkstation.triggermapper;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.GestureDescription;
import android.app.KeyguardManager;
import android.content.SharedPreferences;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.view.accessibility.AccessibilityEvent;
import android.widget.*;

public final class MappingService extends AccessibilityService {
    static MappingService current;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Bindings bindings = new Bindings();
    private String pending;
    private long deadline;
    private SharedPreferences profile;
    private FrameLayout editor;
    private WindowManager wm;
    private String lastResult = "none";
    private String focusState = "waiting";
    private int gestureSequence;
    private String sliderState = "waiting";
    private long sliderAt = -1;
    private String sliderResult = "none";
    private final boolean[] captured = new boolean[2];

    // Only current routing state and one result code, never app names or input history.
    @Override protected void dump(java.io.FileDescriptor fd, java.io.PrintWriter out, String[] args) {
        out.println("Mapper status connected=" + (current == this)
            + " profile=" + (profile != null) + " focus=" + focusState
            + " unlocked=" + unlocked() + " editor=" + (editor != null)
            + " lastResult=" + lastResult + " slider=" + sliderState
            + " sliderAgeMs=" + (sliderAt < 0 ? -1 : SystemClock.elapsedRealtime() - sliderAt)
            + " sliderResult=" + sliderResult);
    }


    @Override protected void onServiceConnected() {
        current = this;
        wm = getSystemService(WindowManager.class);
    }

    void arm(String pkg) {
        pending = pkg;
        deadline = SystemClock.elapsedRealtime() + 15000;
    }

    private boolean unlocked() {
        return getSystemService(PowerManager.class).isInteractive()
            && !getSystemService(KeyguardManager.class).isDeviceLocked()
            && !getSystemService(KeyguardManager.class).isKeyguardLocked();
    }

    @Override public void onAccessibilityEvent(AccessibilityEvent event) {
        if (event.getEventType() != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) return;
        String pkg = String.valueOf(event.getPackageName());
        if (editor != null && pkg.equals(getPackageName())) return;
        SharedPreferences previous = profile;
        profile = null;
        focusState = "display-or-lock";
        if (event.getDisplayId() == Display.DEFAULT_DISPLAY && unlocked()) {
            try {
                focusState = "ineligible";
                if (Profile.allowed(getPackageManager().getApplicationInfo(pkg, 0))) {
                    SharedPreferences p = Profile.prefs(this, pkg);
                    if (p.getBoolean("enabled", false)) profile = p;
                    focusState = profile == null ? "disabled" : "enabled";
                }
            } catch (android.content.pm.PackageManager.NameNotFoundException ignored) { focusState = "unavailable"; }
        }
        if (previous != profile) closeEditor();
        if (pkg.equals(pending) && profile != null && SystemClock.elapsedRealtime() < deadline) {
            pending = null;
            SharedPreferences target = profile;
            handler.postDelayed(() -> {
                if (profile == target && unlocked() && current == this) showEditor(target);
            }, 650);
        }
    }

    @Override protected boolean onKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        if (key == KeyEvent.KEYCODE_PROG_RED || key == KeyEvent.KEYCODE_PROG_GREEN) {
            InputDevice d = event.getDevice();
            int side = d == null ? -1 : Slider.direction(d.getName(), d.isExternal(), d.isVirtual(),
                event.getScanCode(), key == KeyEvent.KEYCODE_PROG_RED, key == KeyEvent.KEYCODE_PROG_GREEN);
            if (side >= 0) {
                if (event.getAction() == KeyEvent.ACTION_UP) {
                    boolean handled = captured[side];
                    captured[side] = false;
                    return handled;
                }
                if (event.getAction() != KeyEvent.ACTION_DOWN) return false;
                if (event.getRepeatCount() != 0) return captured[side];
                captured[side] = handleSlider(side);
                return captured[side];
            }
        }
        int i = Profile.sensor(event);
        if (i == -1) return false;
        if (event.getAction() == KeyEvent.ACTION_UP) return bindings.release(i);
        if (event.getAction() != KeyEvent.ACTION_DOWN) return false;
        return bindings.down(i, event.getRepeatCount(), () -> perform(i));
    }

    private boolean handleSlider(int side) {
        if (!unlocked() || editor != null) return false;
        sliderAt = SystemClock.elapsedRealtime();
        sliderState = side == 1 ? "on" : "off";
        SharedPreferences prefs = getSharedPreferences("slider", MODE_PRIVATE);
        int mode = prefs.getInt("mode",prefs.getBoolean("test",false) ? 1 : 0);
        if (mode == 2) {
            sliderResult = desktop(this,side == 1);
            return true;
        }
        sliderResult = mode == 1 ? "message" : "pass";
        if (mode != 1) return false;
        Toast.makeText(this, side == 1 ? "Game Space ON" : "Game Space OFF",
                       Toast.LENGTH_SHORT).show();
        return true;
    }

    static String desktop(Context c, boolean on) {
        final String host = "org.redmagicworkstation.desktop";
        if (c.getPackageManager().checkSignatures(c.getPackageName(),host)
                != PackageManager.SIGNATURE_MATCH) {
            Toast.makeText(c,"Install the matching Tiro Desktop build",Toast.LENGTH_SHORT).show();
            return "signature-mismatch";
        }
        try {
            if (on) {
                c.startActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                    .setClassName(host,"app.trierarch.MainActivity")
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP));
                return "launch-requested";
            } else {
                c.sendBroadcast(new Intent(host+".IDLE_EXIT").setClassName(host,host+".IdleExit"));
                return "exit-requested";
            }
        } catch (SecurityException | android.content.ActivityNotFoundException error) {
            Toast.makeText(c,"Desktop control unavailable",Toast.LENGTH_SHORT).show();
            return "unavailable";
        }
    }

    private boolean perform(int i) {
        int sequence = ++gestureSequence;
        lastResult = "inactive";
        if (editor != null || (pending != null && SystemClock.elapsedRealtime() < deadline)
                || profile == null || !unlocked() || !profile.getBoolean("enabled", false))
            return false;
        switch (profile.getInt("action" + i, 0)) {
            case 1:
                lastResult = "missing-target";
                Rect r = wm.getCurrentWindowMetrics().getBounds();
                String key = prefix(r, i);
                int x = profile.getInt(key + "x", -1), y = profile.getInt(key + "y", -1);
                if (!r.contains(x, y)) return false;
                Path point = new Path();
                point.moveTo(x, y);
                boolean sent = dispatchGesture(new GestureDescription.Builder()
                    .addStroke(new GestureDescription.StrokeDescription(point, 0, 50)).build(),
                    new GestureResultCallback() {
                        @Override public void onCompleted(GestureDescription g) {
                            if (sequence == gestureSequence) lastResult = "completed";
                        }

                        @Override public void onCancelled(GestureDescription g) {
                            if (sequence == gestureSequence) lastResult = "cancelled";
                        }
                    }, handler);
                lastResult = sent ? "submitted" : "rejected";
                return sent;
            case 2:
            case 3:
                boolean accepted = performGlobalAction(profile.getInt("action" + i, 0) == 2
                        ? GLOBAL_ACTION_BACK : GLOBAL_ACTION_HOME);
                lastResult = accepted ? "submitted" : "rejected";
                return accepted;
            case 4: lastResult = "ignored"; return true;
            default: lastResult = "original"; return false;
        }
    }

    private String prefix(Rect bounds, int i) {
        return wm.getDefaultDisplay().getRotation() + "-" + bounds.width() + "x" + bounds.height() + "-" + i;
    }

    private void position(FrameLayout layer, View dot, float x, float y, int size) {
        int[] offset = new int[2];
        layer.getLocationOnScreen(offset);
        dot.setX(TargetPosition.local(x, offset[0], layer.getWidth(), size));
        dot.setY(TargetPosition.local(y, offset[1], layer.getHeight(), size));
    }

    private void showEditor(SharedPreferences p) {
        closeEditor();
        FrameLayout layer = new FrameLayout(this);
        editor = layer;
        layer.setBackgroundColor(0x44101821);
        Rect bounds = wm.getCurrentWindowMetrics().getBounds();
        int size = Math.round(62 * getResources().getDisplayMetrics().density);
        TextView[] dots = new TextView[2];
        for (int i = 0; i < 2; i++) {
            if (p.getInt("action" + i, 0) != 1) continue;
            String key = prefix(bounds, i);
            TextView dot = dots[i] = new TextView(this);
            dot.setText(i == 0 ? "L +" : "R +");
            dot.setTextSize(19);
            dot.setGravity(Gravity.CENTER);
            dot.setTextColor(Color.BLACK);
            dot.setBackgroundColor(i == 0 ? 0xcc62f3cc : 0xccffaa6b);
            layer.addView(dot, size, size);
            int x = p.getInt(key + "x", bounds.width() * (1 + i * 2) / 4);
            int y = p.getInt(key + "y", bounds.height() / 2);
            layer.post(() -> {
                if (layer == editor) position(layer, dot, x, y, size);
            });
            dot.setOnTouchListener((v, e) -> {
                if (e.getActionMasked() == MotionEvent.ACTION_MOVE) {
                    position(layer, v, e.getRawX(), e.getRawY(), size);
                }
                return true;
            });
        }
        LinearLayout bar = new LinearLayout(this);
        Button save = new Button(this), cancel = new Button(this);
        save.setText("Save targets");
        cancel.setText("Cancel");
        bar.addView(save);
        bar.addView(cancel);
        FrameLayout.LayoutParams box = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL);
        box.topMargin = size;
        layer.addView(bar, box);
        cancel.setOnClickListener(v -> closeEditor());
        save.setOnClickListener(v -> {
            if (p == profile && unlocked() && bounds.equals(wm.getCurrentWindowMetrics().getBounds())) {
                SharedPreferences.Editor edit = p.edit();
                int[] xy = new int[2];
                for (int i = 0; i < 2; i++) if (dots[i] != null) {
                    dots[i].getLocationOnScreen(xy);
                    String key = prefix(bounds, i);
                    edit.putInt(key + "x", xy[0] + size/2).putInt(key + "y", xy[1] + size/2);
                }
                edit.apply();
            }
            closeEditor();
        });
        WindowManager.LayoutParams params = new WindowManager.LayoutParams(-1, -1,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT);
        params.setFitInsetsTypes(0);
        wm.addView(layer, params);
        handler.postDelayed(() -> { if (editor == layer) closeEditor(); }, 45000);
    }

    private void closeEditor() {
        if (editor != null) wm.removeView(editor);
        editor = null;
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        closeEditor();
    }

    @Override public void onInterrupt() {
        pending = null;
        profile = null;
        closeEditor();
    }

    @Override public void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        onInterrupt();
        if (current == this) current = null;
        super.onDestroy();
    }
}
