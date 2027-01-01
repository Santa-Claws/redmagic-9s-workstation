package org.redmagicworkstation.routecheck;

import android.app.Activity;
import android.app.PictureInPictureParams;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.util.Rational;
import android.view.Gravity;
import android.net.NetworkCapabilities;
import android.net.ConnectivityManager;
import android.os.Bundle;
import android.net.Network;
import android.net.LinkProperties;
import android.net.RouteInfo;
import android.os.SystemClock;
import android.text.InputType;
import android.view.View;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.net.*;
import java.io.IOException;
import java.util.concurrent.*;

public final class Check extends Activity {
    private final ExecutorService workers = Executors.newFixedThreadPool(5);
    private volatile boolean closed;

    private Session session;
    private SessionStatus progress;
    private ScrollView controls;
    private TextView compact;
    private boolean resumed;

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
    }

    @Override protected void onPause() {
        resumed = false;
        super.onPause();
    }

    @Override public void onPictureInPictureModeChanged(boolean pinned, Configuration config) {
        super.onPictureInPictureModeChanged(pinned, config);
        if (compact != null) {
            controls.setVisibility(pinned ? View.GONE : View.VISIBLE);
            compact.setVisibility(pinned ? View.VISIBLE : View.GONE);
        }
    }

    private boolean enterCompact() {
        try {
            return enterPictureInPictureMode(new PictureInPictureParams.Builder()
                    .setAspectRatio(new Rational(3, 2)).build());
        } catch (IllegalStateException | SecurityException unavailable) {
            return false;
        }
    }

    private TextView live;
    private DefaultWatch watch;

    @Override public void onStart() {
        super.onStart();
        if (live != null) watch = new DefaultWatch(getSystemService(ConnectivityManager.class), live);
    }

    private void detachWatch() {
        if (watch != null) watch.stop();
        watch = null;
    }

    @Override public void onStop() {
        detachWatch();
        super.onStop();
    }

    @Override public void dump(String prefix, java.io.FileDescriptor fd,
                               java.io.PrintWriter writer, String[] args) {
        writer.println(prefix + "ROUTE_SESSION " + (progress == null ? "inactive"
                : progress.report(isInPictureInPictureMode())));
        writer.println(prefix + "ROUTE_PREFIXES " + (watch == null ? "inactive" : watch.prefixes()));
        writer.println(prefix + "ROUTE_COVERAGE " + (watch == null ? "inactive" : watch.coverage()));
        writer.println(prefix + "ROUTE_WATCH " + (watch == null ? "inactive" : watch.report()));
    }

    interface Probe { void run() throws IOException; }

    private static void connect(InetAddress ip, int port) throws IOException {
        try (Socket s = new Socket()) {
            s.connect(new InetSocketAddress(ip, port), 3500);
        }
    }

    private static void local() throws IOException {
        InetAddress here = InetAddress.getByName("127.0.0.1");
        try (ServerSocket server = new ServerSocket(0, 1, here)) {
            connect(here, server.getLocalPort());
        }
    }

    private void test(TextView label, String name, Probe probe) {
        label.setText(name + " pending");
        workers.submit(() -> {
            String result;
            try {
                probe.run();
                result = "OK";
            } catch (IOException | SecurityException e) {
                result = e.getClass().getSimpleName();
            }
            String line = name + " " + result;
            runOnUiThread(() -> { if (!closed) label.setText(line); });
        });
    }

    private TextView row(LinearLayout box, String text) {
        TextView t = new TextView(this);
        t.setTextSize(18);
        t.setPadding(0, 15, 0, 15);
        t.setText(text);
        box.addView(t);
        return t;
    }

    private boolean hasVpnRoute(InetAddress target) {
        ConnectivityManager cm = getSystemService(ConnectivityManager.class);
        Network network = cm.getActiveNetwork();
        if (network == null) return false;
        NetworkCapabilities caps = cm.getNetworkCapabilities(network);
        LinkProperties links = cm.getLinkProperties(network);
        if (caps == null || !caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
                || links == null) return false;
        // A VPN can install a throw route for an excluded prefix. Reject
        // ambiguous matches even when there is also a matching /10 route.
        if (android.os.Build.VERSION.SDK_INT < 33) return false;
        boolean specific = false;
        for (RouteInfo r : links.getRoutes()) {
            if (!r.matches(target)) continue;
            if (r.getType() != RouteInfo.RTN_UNICAST) return false;
            if (r.getDestination().getPrefixLength() >= 10) specific = true;
        }
        return specific && network.equals(cm.getActiveNetwork());
    }

    private void sessionPanel() {
        detachWatch();
        live = null;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(40, 112, 40, 48);
        row(panel, "Connected session").setTextSize(22);
        row(panel, "One TCP connection to your laptop on port 43871. "
                + "Up to 45 replies. Expand PiP to stop.").setTextSize(15);
        EditText input = new EditText(this);
        input.setHint("Laptop tailnet IPv4");
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD
                | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        input.setImeOptions(EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING | EditorInfo.IME_ACTION_DONE);
        input.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        input.setImportantForContentCapture(View.IMPORTANT_FOR_CONTENT_CAPTURE_NO_EXCLUDE_DESCENDANTS);
        input.setSaveEnabled(false);
        input.setSingleLine();
        panel.addView(input);
        CheckBox keep = new CheckBox(this);
        keep.setText("Keep visible (PiP)");
        keep.setChecked(false);
        keep.setSaveEnabled(false);
        keep.setFilterTouchesWhenObscured(true);
        keep.setEnabled(getPackageManager().hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE));
        panel.addView(keep);
        Button action = new Button(this);
        action.setText("Start session");
        action.setFilterTouchesWhenObscured(true);
        panel.addView(action);
        TextView status = row(panel, "Requires Android 13+ and an explicit VPN route");
        action.setOnClickListener(v -> {
            if (session != null) {
                session.close();
                action.setEnabled(false);
                status.setText("Stopping");
                return;
            }
            String value = input.getText().toString();
            input.getText().clear();
            InetAddress target = Peer.parse(value);
            if (target == null) {
                status.setText("Invalid tailnet IPv4");
                return;
            }
            try {
                if (!hasVpnRoute(target)) {
                    status.setText("No explicit VPN route");
                    return;
                }
                session = new Session();
            } catch (SecurityException denied) {
                status.setText("Network access denied");
                return;
            }
            progress = new SessionStatus(keep.isEnabled() && keep.isChecked());
            keep.setVisibility(View.GONE);
            input.setVisibility(View.GONE);
            action.setText("Stop session");
            status.setText("Connecting");
            Session current = session;
            long submitted = SystemClock.elapsedRealtime();
            workers.submit(() -> {
                boolean allowed;
                try {
                    allowed = hasVpnRoute(target) && SystemClock.elapsedRealtime() - submitted < 3500;
                } catch (SecurityException denied) {
                    allowed = false;
                }
                String result = allowed ? current.run(value, count -> {
                    progress.echo(count);
                    runOnUiThread(() -> {
                        if (closed || !action.isEnabled() || isFinishing()) return;
                        if (progress.enterOnFirstEcho(count, resumed) && !enterCompact()) {
                            Toast.makeText(this, "PiP unavailable. Keep this screen open.",
                                    Toast.LENGTH_SHORT).show();
                        }
                        status.setText("Replies " + count + " / 45");
                        compact.setText(count + " / 45");
                    });
                }, SystemClock::elapsedRealtime) : "Stopped before connect";
                current.close();
                progress.finish();
                runOnUiThread(() -> {
                    if (!closed) {
                        status.setText(result);
                        compact.setText(progress.finalLabel());
                        action.setVisibility(View.GONE);
                    }
                });
            });
        });
        FrameLayout frame = new FrameLayout(this);
        controls = new ScrollView(this);
        controls.addView(panel);
        frame.addView(controls);
        compact = new TextView(this);
        compact.setTextSize(28);
        compact.setGravity(Gravity.CENTER);
        compact.setVisibility(View.GONE);
        frame.addView(compact);
        setContentView(frame);
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(64, 180, 64, 60);
        row(box, "Tiro Route Check").setTextSize(28);
        live = row(box, "");
        row(box, "Live status sends no probes. Coverage counts addresses with advertised unicast routes. Traffic can take other paths. Throw means look elsewhere. Unreachable means reject if selected.").setTextSize(14);
        row(box, "Run once makes one DNS lookup for example.com, TCP connections to Cloudflare DNS on port 443 and a local self-test. No HTTP requests.");
        Button start = new Button(this);
        start.setText("Run once");
        box.addView(start);
        TextView network = row(box, ""), v4 = row(box, ""), v6 = row(box, "");
        TextView dns = row(box, ""), loop = row(box, "");
        InetAddress target = Peer.parse(getIntent().getStringExtra("peer"));
        TextView tail = target == null ? null : row(box, "Tailnet TCP port 22 on " + target.getHostAddress());
        Button connected = new Button(this);
        start.setOnClickListener(v -> {
            connected.setEnabled(false);
            start.setEnabled(false);
            ConnectivityManager cm = getSystemService(ConnectivityManager.class);
            NetworkCapabilities n = cm.getNetworkCapabilities(cm.getActiveNetwork());
            network.setText("Default " + (n == null ? "none" :
                    n.hasTransport(NetworkCapabilities.TRANSPORT_VPN) ? "VPN" :
                    n.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) ? "Wi-Fi" : "other"));
            test(v4, "IPv4", () -> connect(InetAddress.getByName("1.1.1.1"), 443));
            test(v6, "IPv6", () -> connect(InetAddress.getByName("2606:4700:4700::1111"), 443));
            test(dns, "DNS", () -> InetAddress.getAllByName("example.com"));
            if (target != null) test(tail, "Tailnet", () -> connect(target, 22));
            test(loop, "Loopback", Check::local);
        });
        connected.setText("Connected session");
        connected.setOnClickListener(v -> sessionPanel());
        box.addView(connected);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(box);
        setContentView(scroll);
    }
    @Override public void onDestroy() {
        closed = true;
        if (session != null) session.close();
        workers.shutdownNow();
        super.onDestroy();
    }
}
