package org.redmagicworkstation.providertrial;

import android.app.Activity;
import android.app.Application;
import android.content.*;
import android.content.pm.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import android.util.Log;
import android.widget.TextView;

public class Probe extends Activity {
    private static boolean created;
    private String result;

    private static void report(Context c, String code) {
        String prefix = c.getPackageName().endsWith(".swap") ? "R "
                : c.getPackageName().endsWith(".single") ? "S " : "L ";
        Log.i("TiroProvider", prefix + code);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        try {
            result = inspect();
        } catch (Exception refused) {
            result = "CHECK_FAILED";
        }
        TextView label = new TextView(this);
        label.setText(result);
        setContentView(label);
    }

    @Override protected void onResume() {
        super.onResume();
        report(this, result);
    }

    private String inspect() throws Exception {
        String own = getPackageName();
        String authority = own + ".router";
        PackageManager pm = getPackageManager();
        ProviderInfo p = pm.getProviderInfo(new ComponentName(this, Router.class),
                PackageManager.ComponentInfoFlags.of(0));
        ProviderInfo resolved = pm.resolveContentProvider(authority, PackageManager.ComponentInfoFlags.of(0));
        if (resolved == null || !resolved.name.equals(p.name) || !resolved.packageName.equals(own)
                || resolved.flags != p.flags || p.exported || p.grantUriPermissions || p.multiprocess
                || p.readPermission != null || p.writePermission != null || !p.enabled
                || !p.authority.equals(authority) || !p.processName.equals(own)
                || p.applicationInfo.uid != android.os.Process.myUid()
                || !android.os.Process.myUserHandle().equals(UserHandle.getUserHandleForUid(0))
                || checkSelfPermission("android.permission.INTERACT_ACROSS_USERS")
                    != PackageManager.PERMISSION_DENIED) return "UNEXPECTED_IDENTITY";
        // Compare the public flags value to Android 16 ProviderInfo.FLAG_SINGLE_USER.
        if (Application.getProcessName().equals(own + ":inspect")) {
            if (created) return "UNEXPECTED_INIT";
            return (p.flags & 0x40000000) != 0 ? "PM_SINGLE" : "PM_LOCAL";
        }
        if (!Application.getProcessName().equals(own) || !created) return "NOT_PREBOUND";
        try (ContentProviderClient client = getContentResolver().acquireContentProviderClient(authority)) {
            return client != null && client.getLocalContentProvider() instanceof Router
                    ? "RESUMED_LOCAL" : "LOOKUP_FAILED";
        }
    }

    public static final class Inspect extends Probe {}

    public static final class Router extends ContentProvider {
        @Override public boolean onCreate() {
            created = true;
            report(getContext(), "PROVIDER_CREATED");
            return true;
        }
        @Override public String getType(Uri uri) { return null; }
        @Override public Cursor query(Uri uri, String[] p, String s, String[] a, String o) { return null; }
        @Override public Uri insert(Uri uri, ContentValues v) { return null; }
        @Override public int update(Uri uri, ContentValues v, String s, String[] a) { return 0; }
        @Override public int delete(Uri uri, String s, String[] a) { return 0; }
    }
}
