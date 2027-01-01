package androidx.preference;

/** Only the preference surface used by this overlay. */
public final class Preference {
    public interface OnPreferenceClickListener { boolean onPreferenceClick(Preference p); }
    public boolean visible;
    private OnPreferenceClickListener listener;
    public void setOnPreferenceClickListener(OnPreferenceClickListener l) { listener = l; }
    public void setVisible(boolean v) { visible = v; }
    public boolean click() { return listener != null && listener.onPreferenceClick(this); }
}
