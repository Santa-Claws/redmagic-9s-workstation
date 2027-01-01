package org.redmagicworkstation.share;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Parcel;
import android.os.Process;
import android.os.ResultReceiver;
import android.os.UserHandle;
import android.view.WindowManager;
import android.widget.Button;

import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.UUID;

abstract class Trial extends Activity {
    static final Uri ONE = Uri.parse(Marker.ONE);
    static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    static final int MASK = READ | WRITE | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION
            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION;
    static final String PROCESS = UUID.randomUUID().toString();
    static final String RETURN = "reply";
    static final int BASELINE = 1, SHARED = 2, REVOKED = 3;
    String other = "-";
    String status = "INIT";
    Button button;

    static void require(boolean value) {
        if (!value) throw new IllegalStateException();
    }

    // Across APKs the remote class loader can only load the platform type.
    // Keep the local anonymous subclass behind its Binder handle.
    static ResultReceiver remote(ResultReceiver callback) {
        Parcel p = Parcel.obtain();
        try {
            callback.writeToParcel(p, 0);
            p.setDataPosition(0);
            return ResultReceiver.CREATOR.createFromParcel(p);
        } finally {
            p.recycle();
        }
    }

    static int peer(Context ctx, String name) throws PackageManager.NameNotFoundException {
        PackageManager pm = ctx.getPackageManager();
        int uid = pm.getPackageUid(name, 0);
        require(uid >= 10000 && uid < 20000 && uid != Process.myUid()
                && pm.checkSignatures(ctx.getPackageName(), name) == PackageManager.SIGNATURE_MATCH);
        return uid;
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        button = new Button(this);
        button.setFilterTouchesWhenObscured(true);
        setContentView(button);
        show("STOP");
        if (state == null && Build.VERSION.SDK_INT == 36
                && Process.myUserHandle().equals(UserHandle.getUserHandleForUid(10000))) {
            ready();
        }
    }

    void show(String value) {
        status = value;
        button.setText(value);
        button.setEnabled(false);
    }

    abstract void ready();

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        out.println(prefix + "SHARE_TRIAL " + status + " self=" + PROCESS + " peer=" + other);
    }
}
