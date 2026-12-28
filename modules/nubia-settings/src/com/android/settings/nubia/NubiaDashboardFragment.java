// SPDX-License-Identifier: Apache-2.0
package com.android.settings.nubia;

import android.app.settings.SettingsEnums;
import android.content.ActivityNotFoundException;
import android.content.Intent;

import androidx.preference.Preference;

import com.android.settings.R;
import com.android.settings.dashboard.DashboardFragment;
import com.android.settings.search.BaseSearchIndexProvider;
import com.android.settingslib.search.SearchIndexable;

/** A searchable entry point. NubiaParts remains responsible for hardware access. */
@SearchIndexable
public class NubiaDashboardFragment extends DashboardFragment {
    @Override
    public int getMetricsCategory() {
        return SettingsEnums.SETTINGS_SYSTEM_CATEGORY;
    }

    @Override
    protected String getLogTag() {
        return "NubiaDashboard";
    }

    @Override
    protected int getPreferenceScreenResId() {
        return R.xml.tiro_nubia;
    }

    // Keep the optional companion out of the static search index when absent.
    @Override
    public void onResume() {
        super.onResume();
        final String key = "tiro_trigger_mapper";
        final Intent intent = new Intent(Intent.ACTION_MAIN)
                .setClassName("org.redmagicworkstation.triggermapper",
                        "org.redmagicworkstation.triggermapper.Mapper");
        Preference row = findPreference(key);
        if (intent.resolveActivityInfo(requireContext().getPackageManager(), 0) == null) {
            if (row != null) getPreferenceScreen().removePreference(row);
            return;
        }
        if (row != null) return;
        row = new Preference(getPreferenceScreen().getContext());
        row.setKey(key);
        row.setIcon(R.drawable.ic_tiro_triggers);
        row.setTitle(R.string.tiro_mapper_title);
        row.setSummary(R.string.tiro_mapper_summary);
        row.setOnPreferenceClickListener(pref -> {
            try {
                startActivity(intent);
            } catch (ActivityNotFoundException | SecurityException unavailable) {
                pref.setVisible(false);
            }
            return true;
        });
        getPreferenceScreen().addPreference(row);
    }

    public static final BaseSearchIndexProvider SEARCH_INDEX_DATA_PROVIDER =
            new BaseSearchIndexProvider(R.xml.tiro_nubia);
}
