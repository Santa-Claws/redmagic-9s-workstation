// SPDX-License-Identifier: Apache-2.0
package com.android.settings.datausage;

import android.content.Context;
import android.util.AttributeSet;
import android.view.View;
import android.widget.TextView;

import androidx.preference.Preference;
import androidx.preference.PreferenceViewHolder;

/** A dedicated adapter view type keeps long route details out of ordinary recycled rows. */
public final class TiroNetworkStatusPreference extends Preference {
    public TiroNetworkStatusPreference(Context context, AttributeSet attrs) {
        super(context, attrs);
        setSingleLineTitle(false);
    }

    @Override
    public void onBindViewHolder(PreferenceViewHolder holder) {
        super.onBindViewHolder(holder);
        expandText(holder);
    }

    static void expandText(PreferenceViewHolder holder) {
        expand(holder.findViewById(android.R.id.title));
        expand(holder.findViewById(android.R.id.summary));
    }

    private static void expand(View view) {
        if (view instanceof TextView text && text.getMaxLines() != Integer.MAX_VALUE) {
            text.setMaxLines(Integer.MAX_VALUE);
        }
    }
}
