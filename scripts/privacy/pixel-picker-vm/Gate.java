package org.redmagicworkstation.pickervm;

import android.app.Activity;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.os.Process;
import android.provider.MediaStore;
import android.view.*;
import android.widget.Button;
import java.io.*;
import java.util.HashSet;

abstract class Gate extends Activity {
    static final String ROOT = "org.redmagicworkstation.pickervm";
    static final String DONOR = ROOT + ".donor", READER = ROOT + ".reader";
    static final String SENDER = "org.redmagicworkstation.pixelshare";
    static final String AUTH = SENDER + ".copy";
    static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    static final int WRITE = Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    static final int MASK = READ | WRITE | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION
            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION;
    static final Uri COLLECTION = MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);
    static final long LIMIT = 180000;
    final Handler main = new Handler(Looper.getMainLooper());
    private String status = "INIT";
    private Button button;
    private long deadline;
    int donorUid;

    static boolean vm(int sdk, String type, String hw, String product, String device) {
        return sdk == 36 && "userdebug".equals(type)
                && ("cutf_cvm".equals(hw) || "cutf_vm".equals(hw) || "cuttlefish".equals(hw))
                && (("aosp_cf_x86_64_only_phone".equals(product) && "vsoc_x86_64_only".equals(device))
                || ("aosp_cf_x86_64_phone".equals(product) && "vsoc_x86_64".equals(device)));
    }

    static void need(boolean ok) {
        if (!ok) throw new IllegalStateException();
    }

    private final java.util.Map<String, Integer> uids = new java.util.HashMap<>();
    final void check() throws Exception {
        need(!isFinishing() && !isDestroyed() && SystemClock.elapsedRealtime() < deadline);
        PackageManager pm = getPackageManager();
        HashSet<Integer> current = new HashSet<>();
        Signature key = null;
        for (String id : new String[]{DONOR, READER, SENDER}) {
            PackageInfo p = pm.getPackageInfo(id, PackageManager.GET_SIGNING_CERTIFICATES
                    | PackageManager.GET_PERMISSIONS);
            ApplicationInfo app = p.applicationInfo;
            int uid = app.uid;
            need(id.equals(p.packageName) && p.sharedUserId == null && p.requestedPermissions == null
                    && uid >= 10000 && uid < 20000 && current.add(uid)
                    && (uids.get(id) == null || uids.get(id) == uid) && app.targetSdkVersion == 36
                    && (app.flags & ApplicationInfo.FLAG_TEST_ONLY) != 0
                    && (app.flags & ApplicationInfo.FLAG_SYSTEM) == 0);
            if (id.equals(getPackageName())) need(uid == Process.myUid());
            uids.put(id, uid);
            if (id.equals(DONOR)) donorUid = uid;
            Signature[] sig = p.signingInfo.getApkContentsSigners();
            need(!p.signingInfo.hasPastSigningCertificates() && sig.length == 1 && sig[0] != null
                    && (key == null || key.equals(sig[0])));
            key = sig[0];
        }
        ProviderInfo provider = pm.resolveContentProvider(AUTH, 0);
        need(provider != null && SENDER.equals(provider.packageName) && !provider.exported
                && provider.grantUriPermissions && (SENDER + ".CopyProvider").equals(provider.name));
        need(getContentResolver().getPersistedUriPermissions().isEmpty());
    }

    @Override protected final void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        button = new Button(this);
        button.setFilterTouchesWhenObscured(true);
        setContentView(button);
        deadline = SystemClock.elapsedRealtime() + LIMIT;
        main.postDelayed(this::fail, LIMIT);
        try {
            need(state == null && vm(Build.VERSION.SDK_INT, Build.TYPE, Build.HARDWARE,
                    Build.PRODUCT, Build.DEVICE));
            check();
            begin();
        } catch (Exception e) {
            fail();
        }
    }

    abstract void begin() throws Exception;
    interface Action { void run() throws Exception; }

    final void show(String code, String label, Action action) {
        status = code;
        button.setText(code + "\n" + label);
        button.setEnabled(action != null);
        button.setOnClickListener(v -> {
            if (!hasWindowFocus() || !v.isEnabled() || action == null) return;
            v.setEnabled(false);
            try {
                check();
                action.run();
            } catch (Exception e) {
                fail();
            }
        });
    }

    void fail() {
        setResult(RESULT_CANCELED);
        show("STOPPED", "Discard VM", null);
    }

    @Override protected void onDestroy() {
        main.removeCallbacksAndMessages(null);
        super.onDestroy();
    }

    @Override public final void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        out.println(prefix + "PICKER_VM " + status);
    }
}
