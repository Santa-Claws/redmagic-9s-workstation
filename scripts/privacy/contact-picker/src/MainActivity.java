package org.redmagicworkstation.contactpicker;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class MainActivity extends Activity {
    private TextView status;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(24 * getResources().getDisplayMetrics().density);
        page.setPadding(pad, pad, pad, pad);
        TextView text = new TextView(this);
        text.setText("Use a synthetic, local test contact only. This check counts rows "
                + "using the ID column. It saves and displays no contact details.");
        page.addView(text);
        Button pick = new Button(this);
        pick.setText("Choose a test number");
        pick.setFilterTouchesWhenObscured(true);
        pick.setOnClickListener(v -> {
            status.setText("");
            startActivityForResult(new Intent(this, PickerActivity.class), 1);
        });
        page.addView(pick);
        status = new TextView(this);
        page.addView(status);
        setContentView(page);
    }

    @Override protected void onActivityResult(int request, int result, Intent ignored) {
        if (request != 1) return;
        status.setText(result == RESULT_OK ? "One row counted with a temporary read grant."
                : result == RESULT_CANCELED ? "Cancelled or interrupted."
                : "No result. Picker, grant or query checks failed.");
    }
}
