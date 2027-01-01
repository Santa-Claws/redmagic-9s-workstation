package org.redmagicworkstation.routecheck;

import android.app.Activity;
import android.net.NetworkCapabilities;
import android.net.ConnectivityManager;
import android.os.Bundle;
import android.widget.*;
import java.net.*;
import java.io.IOException;
import java.util.concurrent.*;

public final class Check extends Activity {
    private final ExecutorService workers = Executors.newFixedThreadPool(5);
    private volatile boolean closed;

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

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(64, 180, 64, 60);
        row(box, "Tiro Route Check").setTextSize(28);
        row(box, "One DNS lookup for example.com, TCP connections to Cloudflare DNS on port 443 and a local self-test. No HTTP requests.");
        Button start = new Button(this);
        start.setText("Run once");
        box.addView(start);
        TextView network = row(box, ""), v4 = row(box, ""), v6 = row(box, "");
        TextView dns = row(box, ""), loop = row(box, "");
        InetAddress target = Peer.parse(getIntent().getStringExtra("peer"));
        TextView tail = target == null ? null : row(box, "Tailnet TCP port 22 on " + target.getHostAddress());
        start.setOnClickListener(v -> {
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
        setContentView(box);
    }
    @Override public void onDestroy() {
        closed = true;
        workers.shutdownNow();
        super.onDestroy();
    }
}
