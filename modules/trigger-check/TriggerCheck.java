package org.redmagicworkstation.triggercheck;

import android.app.Activity;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class TriggerCheck extends Activity {
    private final TextView[] cards = new TextView[2];
    private final int[] presses = new int[2];
    private final boolean[] held = new boolean[2];
    private final int[] accent = {0xff62f3cc, 0xffffaa6b};

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private TextView label(String text, int size, int color) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setGravity(Gravity.CENTER);
        view.setTypeface(Typeface.MONOSPACE);
        return view;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xff0a1018);
        root.setPadding(dp(22), dp(48), dp(22), dp(42));
        root.addView(label("TIRO   /   TRIGGER CHECK", 17, 0xffeef5ff));
        LinearLayout row = new LinearLayout(this);
        root.addView(row, new LinearLayout.LayoutParams(-1, 0, 1));
        for (int i = 0; i < 2; i++) {
            if (state != null) presses[i] = state.getInt("presses" + i);
            cards[i] = label("", 20, accent[i]);
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -1, 1);
            params.setMargins(dp(4), dp(22), dp(4), dp(22));
            row.addView(cards[i], params);
            render(i);
        }
        TextView reset = label("RESET COUNTS", 15, 0xffc8d4e4);
        reset.setPadding(0, dp(14), 0, dp(14));
        reset.setOnClickListener(v -> {
            for (int i = 0; i < 2; i++) {
                presses[i] = 0;
                render(i);
            }
        });
        root.addView(reset);
        setContentView(root);
    }

    private void render(int i) {
        GradientDrawable panel = new GradientDrawable();
        panel.setCornerRadius(dp(22));
        panel.setColor(held[i] ? accent[i] : 0xff152130);
        panel.setStroke(dp(1), accent[i]);
        cards[i].setBackground(panel);
        cards[i].setTextColor(held[i] ? 0xff0a1018 : accent[i]);
        cards[i].setText((i == 0 ? "LEFT F7" : "RIGHT F8") + "\n\n" +
                presses[i] + "\n\n" + (held[i] ? "HELD" : "READY"));
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        android.view.InputDevice device = event.getDevice();
        int function = key == KeyEvent.KEYCODE_F7 ? 7 : key == KeyEvent.KEYCODE_F8 ? 8 : -1;
        int i = device == null ? -1 : org.redmagicworkstation.input.Shoulder.identify(
                device.getName(), device.isExternal(), device.isVirtual(), event.getScanCode(), function);
        if (i < 0) {
            return super.dispatchKeyEvent(event);
        }
        if (event.getAction() == KeyEvent.ACTION_DOWN) {
            if (!held[i] && event.getRepeatCount() == 0) presses[i]++;
            held[i] = true;
        } else if (event.getAction() == KeyEvent.ACTION_UP) {
            held[i] = false;
        } else {
            return super.dispatchKeyEvent(event);
        }
        render(i);
        return true;
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        for (int i = 0; i < 2; i++) state.putInt("presses" + i, presses[i]);
    }

    @Override protected void onPause() {
        super.onPause();
        for (int i = 0; i < 2; i++) {
            held[i] = false;
            render(i);
        }
    }
}
