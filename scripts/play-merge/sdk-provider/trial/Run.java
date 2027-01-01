package org.redmagicworkstation.rpctrial;

import android.app.Activity;
import android.content.ContentResolver;
import android.content.pm.PackageManager;
import android.content.pm.ProviderInfo;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Process;
import android.os.RemoteException;
import android.widget.TextView;
import java.io.FileDescriptor;
import java.io.PrintWriter;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class Run extends Activity {
    private static final String BASE = "org.redmagicworkstation.rpctrial";
    private static final String PEER = BASE + ".receiver";
    private static final String AUTHORITY = PEER + ".RpcProvider";
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private volatile String status = "PENDING";
    private TextView label;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        label = new TextView(this);
        label.setText("PROVIDER_TRIAL PENDING");
        setContentView(label);
        if (!(BASE + ".RUN").equals(getIntent().getAction())) {
            finishTrial("FAIL_ACTION");
            return;
        }
        main.postDelayed(() -> finishTrial("TIMEOUT"), 12000);
        worker.execute(() -> {
            String result = runTrial();
            main.post(() -> finishTrial(result));
        });
    }

    private static boolean rejected(ContentResolver cr, String method, String arg, Bundle extras, String reason) {
        try {
            cr.call(AUTHORITY, method, arg, extras);
            return false;
        } catch (SecurityException e) {
            return reason.equals(e.getMessage());
        }
    }

    private static IBinder receipt(Bundle response) throws RemoteException {
        if (response == null || response.size() != 1) return null;
        IBinder token = response.getBinder("binder");
        if (token == null || token instanceof android.os.Binder
                || !token.isBinderAlive() || !token.pingBinder()) return null;
        String descriptor = token.getInterfaceDescriptor();
        return descriptor == null || descriptor.isEmpty() ? token : null;
    }

    private String runTrial() {
        try {
            PackageManager pm = getPackageManager();
            ProviderInfo p = pm.resolveContentProvider(AUTHORITY, 0);
            if (!(BASE + ".client").equals(getPackageName()) || p == null || !AUTHORITY.equals(p.authority)
                    || !PEER.equals(p.packageName) || !p.enabled || !p.exported || !p.directBootAware
                    || !"app.grapheneos.gmscompat.RpcProvider".equals(p.name)
                    || p.applicationInfo.uid == Process.myUid() || p.grantUriPermissions
                    || pm.checkSignatures(PEER, getPackageName()) != PackageManager.SIGNATURE_MATCH) {
                return "FAIL_PEER";
            }
            ContentResolver cr = getContentResolver();
            IBinder first = receipt(cr.call(AUTHORITY, "1", null, null));
            if (first == null) return "FAIL_FIRST";
            if (!rejected(cr, "0", null, null, "RPC_ROLE")) return "FAIL_ROLE";
            for (String method : new String[] {"", "+0", "-0", "00", "01", "+1", "1 ", " 1", "1\n",
                    "２", "١", "2", "-1", "2147483648", "1.0", "null"}) {
                if (!rejected(cr, method, null, null, "RPC_SHAPE")) return "FAIL_METHOD";
            }
            Bundle one = new Bundle(1);
            one.putString("trial", "probe");
            for (String method : new String[] {"0", "1"}) {
                if (!rejected(cr, method, "", null, "RPC_SHAPE")
                        || !rejected(cr, method, "probe", null, "RPC_SHAPE")
                        || !rejected(cr, method, null, new Bundle(), "RPC_SHAPE")
                        || !rejected(cr, method, null, one, "RPC_SHAPE")) return "FAIL_ARGUMENTS";
            }
            IBinder second = receipt(cr.call(Uri.parse("content://" + AUTHORITY), "1", null, null));
            if (second == null || first == second) return "FAIL_LAST";
            return "PASS";
        } catch (RemoteException | RuntimeException e) {
            return "FAIL_TRANSPORT";
        }
    }

    private void finishTrial(String result) {
        if (!status.equals("PENDING")) return;
        status = result;
        label.setText("PROVIDER_TRIAL " + result);
        main.removeCallbacksAndMessages(null);
        worker.shutdownNow();
    }

    @Override protected void onDestroy() {
        finishTrial("CANCELLED");
        super.onDestroy();
    }

    @Override public void dump(String prefix, FileDescriptor fd, PrintWriter out, String[] args) {
        out.println(prefix + "PROVIDER_TRIAL " + status);
    }
}
