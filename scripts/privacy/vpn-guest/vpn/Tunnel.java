package org.redmagicworkstation.guest.vpn;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Intent;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import android.util.Log;

import java.nio.ByteBuffer;

public final class Tunnel extends VpnService {
    private static final String CLIENT = "org.redmagicworkstation.guest.client";
    private Thread reader;

    @Override public int onStartCommand(Intent command, int flags, int id) {
        org.redmagicworkstation.guest.Guest.requireOwner();
        String mode = command.getAction();
        getSystemService(NotificationManager.class).createNotificationChannel(
                new NotificationChannel("lab", "Guest split VPN", NotificationManager.IMPORTANCE_LOW));
        startForeground(1, new Notification.Builder(this, "lab")
                .setSmallIcon(android.R.drawable.ic_dialog_info).setContentTitle("Guest split VPN").build());
        try {
            closeReader();
            if ("off".equals(mode)) {
                stopSelf(id);
                return START_NOT_STICKY;
            }
            int subnet = "b".equals(mode) ? 18 : 17;
            // Omitting the client must never sweep in every other UID.
            String allowed = "omit".equals(mode) ? getPackageName() : CLIENT;
            ParcelFileDescriptor tun = new Builder().setSession("Guest split VPN")
                    .addAddress("10.156.0.1", 32).addRoute("10.156." + subnet + ".0", 24)
                    .addAllowedApplication(allowed).establish();
            if (tun == null) throw new IllegalStateException("No VPN consent");
            reader = new Thread(() -> reflect(tun, subnet));
            reader.start();
            Log.i("GuestTunnel", "ready=" + mode + " uid=" + android.os.Process.myUid());
        } catch (Exception e) {
            Log.e("GuestTunnel", "start failed", e);
            stopSelf();
        }
        return START_NOT_STICKY;
    }

    private void closeReader() throws InterruptedException {
        if (reader == null) return;
        reader.interrupt();
        reader.join(1000);
        if (reader.isAlive()) throw new IllegalStateException("Tunnel did not close");
        reader = null;
    }

    @Override public void onDestroy() {
        try {
            closeReader();
            Log.i("GuestTunnel", "stopped");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        super.onDestroy();
    }

    private void reflect(ParcelFileDescriptor tun, int subnet) {
        try (ParcelFileDescriptor owned = tun) {
            StructPollfd poll = new StructPollfd();
            poll.fd = owned.getFileDescriptor();
            poll.events = (short) OsConstants.POLLIN;
            StructPollfd[] fds = {poll};
            byte[] bytes = new byte[2048];
            ByteBuffer ip = ByteBuffer.wrap(bytes);
            while (!Thread.currentThread().isInterrupted()) {
                if (Os.poll(fds, 100) == 0) continue;
                if ((poll.revents & OsConstants.POLLIN) == 0) break;
                int n = Os.read(poll.fd, bytes, 0, bytes.length);
                // Accept only our IPv4 UDP marker at the one selected test destination.
                if (n != 36 || ip.get(0) != 0x45 || ip.getShort(2) != 36 || ip.get(9) != 17
                        || (ip.getShort(6) & 0x3fff) != 0 || ip.getInt(12) != 0x0a9c0001
                        || ip.getInt(16) != (0x0a9c0009 | subnet << 8)
                        || ip.getShort(22) != 4242 || ip.getShort(24) != 16
                        || ip.getInt(28) != 0x4c414201) continue;
                // Exchanging addresses and ports preserves both one's-complement sums.
                int source = ip.getInt(12);
                short port = ip.getShort(20);
                ip.putInt(12, ip.getInt(16)).putInt(16, source);
                ip.putShort(20, ip.getShort(22)).putShort(22, port);
                if (Os.write(poll.fd, bytes, 0, n) == n) {
                    Log.i("GuestTunnel", "echo=" + subnet);
                }
            }
        } catch (Exception e) {
            Log.e("GuestTunnel", "reader failed", e);
            stopSelf();
        }
    }
}
