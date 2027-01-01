// SPDX-License-Identifier: Apache-2.0
package com.android.settings.datausage;

import android.content.Context;
import android.util.AttributeSet;

import androidx.preference.PreferenceViewHolder;

import com.android.settingslib.RestrictedPreference;

/** Preserve RestrictedPreference binding, including the disabled-by-admin summary. */
public final class TiroTailscalePreference extends RestrictedPreference {
    public TiroTailscalePreference(Context context, AttributeSet attrs) {
        super(context, attrs);
        setSingleLineTitle(false);
    }

    @Override
    public void onBindViewHolder(PreferenceViewHolder holder) {
        super.onBindViewHolder(holder);
        TiroNetworkStatusPreference.expandText(holder);
    }
}
