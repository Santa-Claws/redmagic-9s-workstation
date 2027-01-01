package org.redmagicworkstation.guest.client;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.system.ErrnoException;
import android.system.OsConstants;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.concurrent.ThreadLocalRandom;

public final class Probe extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent request) {
        org.redmagicworkstation.guest.Guest.requireOwner();
        PendingResult pending = goAsync();
        new Thread(() -> {
            try {
                String network = currentNetwork(context.getSystemService(ConnectivityManager.class));
                pending.setResultData("uid=" + android.os.Process.myUid() + " default=" + network
                        + " loop=" + probe(0) + " a=" + probe(17) + " b=" + probe(18));
            } finally {
                pending.finish();
            }
        }).start();
    }

    @SuppressWarnings("deprecation") // Check the complete visible snapshot before sending.
    private static String currentNetwork(ConnectivityManager cm) {
        for (Network network : cm.getAllNetworks()) {
            NetworkCapabilities caps = cm.getNetworkCapabilities(network);
            if (caps == null || !caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)) {
                throw new IllegalStateException("Unexpected network");
            }
        }
        Network current = cm.getActiveNetwork();
        if (current == null) return "none";
        NetworkCapabilities caps = cm.getNetworkCapabilities(current);
        if (caps == null || !caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)) {
            throw new IllegalStateException("Unexpected default network");
        }
        return "vpn";
    }

    // No DNS, network binding, retry or socket reuse. Loopback sends to this socket itself.
    private static String probe(int subnet) {
        byte[] data = ByteBuffer.allocate(8).putInt(0x4c414201)
                .putInt(ThreadLocalRandom.current().nextInt()).array();
        try {
            InetAddress address = InetAddress.getByAddress(subnet == 0
                    ? new byte[]{127, 0, 0, 1} : new byte[]{10, (byte) 156, (byte) subnet, 9});
            try (DatagramSocket socket = new DatagramSocket(0, subnet == 0 ? address : null)) {
                socket.setSoTimeout(1200);
                socket.connect(address, subnet == 0 ? socket.getLocalPort() : 4242);
                socket.send(new DatagramPacket(data, data.length));
                DatagramPacket reply = new DatagramPacket(new byte[9], 9);
                socket.receive(reply);
                return reply.getLength() == data.length
                        && Arrays.equals(data, Arrays.copyOf(reply.getData(), data.length))
                        ? "echo" : "bad";
            }
        } catch (SocketTimeoutException e) {
            return "timeout";
        } catch (IOException | RuntimeException e) {
            for (Throwable cause = e; cause != null; cause = cause.getCause()) {
                if (cause instanceof ErrnoException) {
                    return OsConstants.errnoName(((ErrnoException) cause).errno);
                }
            }
            return e.getClass().getSimpleName();
        }
    }
}
