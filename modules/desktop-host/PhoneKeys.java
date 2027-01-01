// SPDX-License-Identifier: GPL-3.0-or-later
package org.redmagicworkstation.desktop;

import android.app.Activity;
import android.graphics.drawable.GradientDrawable;
import android.os.SystemClock;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import java.lang.reflect.Method;

/** Activity-local controls for the pinned Trierarch Wayland view. */
final class PhoneKeys extends LinearLayout {
    private final Activity activity;
    private final InputMethodManager ime;
    private final LinearLayout keys;
    private final View editor;
    private View surface;
    private Method send;

    PhoneKeys(Activity a) {
        super(a);
        activity = a;
        ime = a.getSystemService(InputMethodManager.class);
        setOrientation(HORIZONTAL);
        setVisibility(GONE);
        GradientDrawable bg = new GradientDrawable();
        bg.setCornerRadius(dp(17));
        bg.setColor(0xed182236);
        bg.setStroke(dp(1),0x6645daca);
        setBackground(bg);
        editor = new View(a) {
            @Override public boolean onCheckIsTextEditor() { return true; }
            @Override public InputConnection onCreateInputConnection(EditorInfo info) {
                if (!active()) return null;
                InputConnection connection = surface.onCreateInputConnection(info);
                info.inputType = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE
                    | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD;
                info.imeOptions |= EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING;
                return connection;
            }
        };
        editor.setFocusableInTouchMode(true);
        editor.setImportantForAutofill(IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        addView(editor, 1, 1);
        button(this, ">_", "Toggle code keyboard", this::toggle);
        keys = new LinearLayout(a);
        addView(keys);
        keys.setVisibility(GONE);
        button(keys,"+T","Launch terminal", () -> chord(125,28))
            .setTooltipText("For both slider and tirolab, select Tiro Desktop in per-app VPN settings.");
        button(keys,"Esc","Escape", () -> chord(0,1));
        button(keys,"Tab","Tab", () -> chord(0,15));
        button(keys,"^C","Control C", () -> chord(29,46));
        button(keys,"←","Left", () -> chord(0,105));
        button(keys,"↑","Up", () -> chord(0,103));
        button(keys,"↓","Down", () -> chord(0,108));
        button(keys,"→","Right", () -> chord(0,106));
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(-2,-2, Gravity.TOP | Gravity.LEFT);
        lp.topMargin = dp(4);
        lp.leftMargin = dp(4);
        a.addContentView(this, lp);
        getViewTreeObserver().addOnGlobalLayoutListener(this::refresh);
    }

    private int dp(int n) { return Math.round(n*getResources().getDisplayMetrics().density); }

    private TextView button(LinearLayout row, String label, String description, Runnable action) {
        TextView key = new TextView(activity);
        key.setGravity(Gravity.CENTER);
        key.setText(label);
        key.setTextSize(14);
        key.setContentDescription(description);
        key.setTextColor(row == this ? 0xff62f1cc : 0xfff1f6ff);
        key.setOnClickListener(v -> { if (active()) action.run(); });
        row.addView(key, dp(40), dp(40));
        return key;
    }

    private boolean active() {
        return surface != null && surface.isShown() && activity.hasWindowFocus();
    }

    private View find(View v) {
        if (!v.isShown()) return null;
        if (v.getClass().getName().equals("app.trierarch.wayland.WaylandSurfaceView")) return v;
        if (v instanceof ViewGroup && v != this) {
            ViewGroup group = (ViewGroup)v;
            for (int i=0; i<group.getChildCount(); i++) {
                View found = find(group.getChildAt(i));
                if (found != null) return found;
            }
        }
        return null;
    }

    private void refresh() {
        if (surface == null || !surface.isShown()) surface = find(activity.findViewById(android.R.id.content));
        setVisibility(surface == null ? GONE : VISIBLE);
        WindowInsets insets = getRootWindowInsets();
        boolean open = insets != null && insets.isVisible(WindowInsets.Type.ime());
        keys.setVisibility(open ? VISIBLE : GONE);
    }

    private void toggle() {
        if (keys.getVisibility() == VISIBLE) {
            ime.hideSoftInputFromWindow(getWindowToken(),0);
            surface.requestFocus();
        } else if (editor.requestFocus()) {
            ime.restartInput(editor);
            ime.showSoftInput(editor, InputMethodManager.SHOW_IMPLICIT);
        }
    }

    private void key(int code, boolean down) throws ReflectiveOperationException {
        if (send == null) send = Class.forName("app.trierarch.wayland.WaylandBridge")
            .getMethod("setKeyboardEvdevKey",int.class,boolean.class,int.class);
        send.invoke(null,code,down,(int)SystemClock.uptimeMillis());
    }

    private void chord(int modifier, int code) {
        try {
            if (modifier != 0) key(modifier,true);
            try {
                key(code,true);
                key(code,false);
            } finally {
                if (modifier != 0) key(modifier,false);
            }
        } catch (ReflectiveOperationException e) {
            Toast.makeText(activity,"Desktop keys unavailable",Toast.LENGTH_SHORT).show();
        }
    }
}
