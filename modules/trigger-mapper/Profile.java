package org.redmagicworkstation.triggermapper;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.view.KeyEvent;

final class Profile {
    static final String LAB = "org.redmagicworkstation.triggercheck";
    static final String[] ACTIONS = {"Original key", "Tap screen", "Back", "Home", "Ignore"};
    static final String[] LABELS = {"Left   /   F7", "Right   /   F8"};

    static boolean allowed(ApplicationInfo app) {
        return app != null && (LAB.equals(app.packageName)
            || app.category == ApplicationInfo.CATEGORY_GAME
            || (app.flags & ApplicationInfo.FLAG_IS_GAME) != 0);
    }

    static SharedPreferences prefs(Context context, String pkg) {
        return context.getSharedPreferences("profile-" + pkg, Context.MODE_PRIVATE);
    }

    static int sensor(KeyEvent event) {
        int key = event.getKeyCode();
        if (key != KeyEvent.KEYCODE_F7 && key != KeyEvent.KEYCODE_F8) return -1;
        android.view.InputDevice device = event.getDevice();
        return device == null ? -1 : org.redmagicworkstation.input.Shoulder.identify(
                device.getName(), device.isExternal(), device.isVirtual(), event.getScanCode(),
                key == KeyEvent.KEYCODE_F7 ? 7 : 8);
    }
}
