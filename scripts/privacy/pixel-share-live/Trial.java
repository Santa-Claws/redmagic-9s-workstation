package org.redmagicworkstation.pixellab;

import android.app.Activity;
import android.app.ActivityOptions;
import android.content.Intent;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.os.Process;
import android.view.WindowManager;
import android.widget.TextView;
import java.io.*;
import java.util.*;

abstract class Trial extends Activity {
    static final String ROOT = "org.redmagicworkstation.pixellab";
    static final String DONOR = ROOT + ".donor", READER = ROOT + ".reader", WITNESS = ROOT + ".witness";
    static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    static final int MASK = READ | WRITE | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION
            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION;
    static final int REQUEST = 1, READY = 2, STOPPED = 3, NEAR = 4, EXPIRED = 5;
    static final int HELD_DENIED = 51, HELD_EOF = 52, HELD_BYTES = 53, HELD_IO = 54;

    static String outcome(boolean expiry, int result) {
        String prefix = (expiry ? "EXPIRY" : "REVOKE") + "_FRESH_DENIED_HELD_";
        switch (result) {
            case HELD_DENIED: return prefix + "DENIED";
            case HELD_EOF: return prefix + "EOF";
            case HELD_BYTES: return prefix + "BYTES";
            case HELD_IO: return prefix + "IO";
            default: throw new IllegalStateException();
        }
    }

    final Handler main = new Handler(Looper.getMainLooper());
    String status = "INIT";
    TextView label;
    private final Map<String,Integer> uids = new HashMap<>();

    static void require(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    static Uri token(String id) {
        require(id != null && id.length() == 36);
        UUID uuid = UUID.fromString(id);
        require(uuid.toString().equals(id) && uuid.version() == 4 && uuid.variant() == 2);
        return Uri.parse("content://" + ROOT + ".copy/" + id);
    }

    // Pass only the platform parcelable type. The local subclass stays here.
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

    final void identities() throws Exception {
        PackageManager pm = getPackageManager();
        Signature signer = null;
        Set<Integer> distinct = new HashSet<>();
        for (String name : new String[]{DONOR, READER, WITNESS}) {
            PackageInfo pkg = pm.getPackageInfo(name, PackageManager.GET_SIGNING_CERTIFICATES
                    | PackageManager.GET_PERMISSIONS);
            int uid = pkg.applicationInfo.uid;
            require(name.equals(pkg.packageName) && uid >= 10000 && uid < 20000 && distinct.add(uid)
                    && (pkg.applicationInfo.flags & ApplicationInfo.FLAG_TEST_ONLY) != 0
                    && pkg.sharedUserId == null && pkg.requestedPermissions == null
                    && pkg.applicationInfo.targetSdkVersion == 36);
            Integer prev = uids.put(name, uid);
            require(prev == null || prev == uid);
            SigningInfo info = pkg.signingInfo;
            Signature[] current = info.getApkContentsSigners();
            require(!info.hasPastSigningCertificates() && current.length == 1 && current[0] != null
                    && (signer == null || signer.equals(current[0])));
            signer = current[0];
        }
        require(uids.get(getPackageName()) == Process.myUid());
    }

    static boolean caller(String expected, String resultTarget, String origin, int uid, int observed) {
        return expected.equals(resultTarget) && expected.equals(origin) && uid == observed;
    }

    final void from(String expected) {
        require(caller(expected, getCallingPackage(), getInitialCaller().getPackage(),
                uids.get(expected), getInitialCaller().getUid()));
    }

    final void launch(Intent i) {
        startActivityForResult(i, REQUEST, ActivityOptions.makeBasic()
                .setShareIdentityEnabled(true).toBundle());
    }

    interface Open { Closeable attempt() throws IOException; }

    static boolean denied(Open f) throws IOException {
        Closeable fd;
        try {
            fd = f.attempt();
        } catch (SecurityException e) {
            return e.getClass() == SecurityException.class;
        }
        if (fd != null) fd.close();
        return false;
    }

    final void grant(Uri uri, boolean read) throws IOException {
        int pid = Process.myPid(), uid = Process.myUid();
        require(getContentResolver().getPersistedUriPermissions().isEmpty());
        require(checkUriPermission(uri, pid, uid, WRITE) == PackageManager.PERMISSION_DENIED);
        require(checkUriPermission(uri, pid, uid, READ) == (read
                ? PackageManager.PERMISSION_GRANTED : PackageManager.PERMISSION_DENIED));
        if (!read) require(denied(() -> getContentResolver().openFileDescriptor(uri, "r")));
    }

    @Override protected final void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        label = new TextView(this);
        setContentView(label);
        show("INIT");
        try {
            require(state == null && Build.VERSION.SDK_INT == 36);
            identities();
            runTest();
        } catch (Exception e) {
            fail();
        }
    }

    abstract void runTest() throws Exception;

    final void show(String value) {
        status = value;
        label.setText("PIXEL_LIVE " + status);
    }

    void fail() {
        setResult(RESULT_CANCELED);
        finish();
    }

    @Override protected void onDestroy() {
        main.removeCallbacksAndMessages(null);
        super.onDestroy();
    }

    @Override public final void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        out.println(prefix + "PIXEL_LIVE " + status);
    }
}
