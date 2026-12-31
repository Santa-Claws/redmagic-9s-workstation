package org.redmagicworkstation.triggermapper;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ResolveInfo;
import android.os.Bundle;
import android.provider.Settings;
import android.view.View;
import android.widget.*;
import java.util.TreeMap;

public final class Mapper extends Activity {
    private LinearLayout body;
    private String selected;
    private final Spinner[] actions = new Spinner[2];
    private Switch enabled;

    int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    TextView label(String title, int size, int color) {
        TextView t = new TextView(this);
        t.setText(title);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setPadding(0, dp(10), 0, dp(5));
        body.addView(t);
        return t;
    }

    void button(String name, Runnable task) {
        Button b = new Button(this);
        b.setText(name);
        b.setAllCaps(false);
        b.setOnClickListener(v -> task.run());
        body.addView(b);
    }

    Spinner spinner(String[] choices) {
        Spinner spinner = new Spinner(this);
        spinner.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, choices));
        spinner.setMinimumHeight(dp(48));
        body.addView(spinner);
        return spinner;
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (state != null) selected = state.getString("selected");
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("selected", selected);
    }

    @Override protected void onResume() {
        super.onResume();
        ScrollView scroll = new ScrollView(this);
        body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(24), dp(52), dp(24), dp(56));
        body.setBackgroundColor(0xff101821);
        scroll.addView(body);
        setContentView(scroll);
        label("NUBIA    /    SHOULDER CONTROLS", 14, 0xff65f2ce);
        label("Trigger mappings", 28, 0xffffffff);
        label(MappingService.current == null ? "Mapper disconnected" : "Mapper connected", 16, 0xffbdd4e4);
        button("Android accessibility settings", () ->
            startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)));
        SharedPreferences slider = getSharedPreferences("slider", MODE_PRIVATE);
        label("Game Space switch", 16, 0xff65f2ce);
        Spinner mode = spinner(new String[]{"Original keys", "Show ON and OFF", "Tiro Desktop"});
        mode.setSelection(slider.getInt("mode", slider.getBoolean("test",false) ? 1 : 0));
        mode.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int index, long id) {
                slider.edit().putInt("mode",index).apply();
            }
            public void onNothingSelected(AdapterView<?> a) {}
        });
        label("ON opens Hyprland. OFF returns to Android and closes an empty desktop. Save work first. Android can stop background apps.", 14, 0xffbdd4e4);
        button("Open Tiro Desktop", () -> MappingService.desktop(this,true));
        button("Request idle exit", () -> MappingService.desktop(this,false));
        TreeMap<String,String> games = new TreeMap<>();
        Intent query = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        for (ResolveInfo item : getPackageManager().queryIntentActivities(query, 0)) {
            if (Profile.allowed(item.activityInfo.applicationInfo)) {
                String pkg = item.activityInfo.packageName;
                games.put(pkg, item.loadLabel(getPackageManager()).toString());
            }
        }
        if (games.isEmpty()) {
            label("Install Trigger Check or an app marked as a game to create a profile.", 17, 0xffffffff);
            return;
        }
        String[] packages = games.keySet().toArray(new String[0]);
        label("Game or test app", 14, 0xff65f2ce);
        Spinner picker = spinner(games.values().toArray(new String[0]));
        enabled = new Switch(this);
        enabled.setText("Enable this profile");
        enabled.setMinimumHeight(dp(50));
        body.addView(enabled);
        for (int i = 0; i < 2; i++) {
            label(Profile.LABELS[i], 16, 0xff65f2ce);
            actions[i] = spinner(Profile.ACTIONS);
        }
        int start = Math.max(0, java.util.Arrays.asList(packages).indexOf(selected));
        picker.setSelection(start);
        load(packages[start]);
        picker.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
            public void onItemSelected(AdapterView<?> a, View v, int i, long id) { load(packages[i]); }
            public void onNothingSelected(AdapterView<?> a) {}
        });
        button("Save profile", this::save);
        button("Save & position targets in app", () -> {
            if (MappingService.current == null || !enabled.isChecked() ||
                (actions[0].getSelectedItemPosition() != 1 && actions[1].getSelectedItemPosition() != 1)) {
                message("Connect mapper, enable profile and select Tap screen first.");
                return;
            }
            Intent launch = getPackageManager().getLaunchIntentForPackage(selected);
            if (launch == null) return;
            save();
            MappingService.current.arm(selected);
            startActivity(launch);
        });
        button("Reset this profile", () -> {
            Profile.prefs(this, selected).edit().clear().apply();
            load(selected);
        });
        label("Tap targets are saved separately for each rotation. Taps can interrupt other touches. Save before switching games.", 15, 0xffbdd4e4);
    }

    void message(String text) { Toast.makeText(this, text, Toast.LENGTH_SHORT).show(); }

    void load(String pkg) {
        selected = pkg;
        SharedPreferences p = Profile.prefs(this, pkg);
        enabled.setChecked(p.getBoolean("enabled", false));
        for (int i = 0; i < 2; i++) actions[i].setSelection(p.getInt("action" + i, 0));
    }

    void save() {
        SharedPreferences.Editor edit = Profile.prefs(this, selected).edit();
        for (int i = 0; i < 2; i++) edit.putInt("action" + i, actions[i].getSelectedItemPosition());
        edit.putBoolean("enabled", enabled.isChecked()).apply();
        message("Profile saved");
    }
}
