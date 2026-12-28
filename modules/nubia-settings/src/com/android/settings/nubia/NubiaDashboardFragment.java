// SPDX-License-Identifier: Apache-2.0
package com.android.settings.nubia;

import android.app.settings.SettingsEnums;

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

    public static final BaseSearchIndexProvider SEARCH_INDEX_DATA_PROVIDER =
            new BaseSearchIndexProvider(R.xml.tiro_nubia);
}
