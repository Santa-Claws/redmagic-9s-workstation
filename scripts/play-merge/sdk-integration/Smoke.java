// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import android.content.Context;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;

// Only for host replay. Model identity and snapshot delivery, never Android authorization.
final class Receipt {
    static void checkPair(Context unused, String checked) {
        if (!"client".equals(checked)) throw new SecurityException("RPC_PAIR");
    }
}

final class PinnedHolder {
    static byte[] data;
    static int reads;
    static byte[] readSnapshot(Context unused) {
        reads++;
        return data;
    }
}

final class Smoke {
    private static void denied(String name, String reason) {
        try {
            ProjectionCall.read(null, name);
        } catch (SecurityException e) {
            if (reason.equals(e.getMessage())) return;
        }
        throw new AssertionError("Expected " + reason);
    }

    public static void main(String[] args) throws Exception {
        String text = Files.readString(Path.of("179"));
        denied("probe", "RPC_PAIR");
        if (PinnedHolder.reads != 0) throw new AssertionError("premature read");
        denied("client", "RPC_CONFIG");
        PinnedHolder.data = text.getBytes(StandardCharsets.UTF_8);
        var result = ProjectionCall.read(null, "client");
        if (result.size() != 1 || result.getInt("v179.disabled", -1) != 63) throw new AssertionError();
        for (String row : Projection.SOURCES) {
            String key = "disable " + row;
            for (String alt : new String[]{"enable " + row, "disable " + row + "Other"}) {
                String changed = text.replace(key, alt);
                if (changed.equals(text)) throw new AssertionError();
                PinnedHolder.data = changed.getBytes(StandardCharsets.UTF_8);
                denied("client", "RPC_CONFIG");
            }
        }
        System.out.println("Host projection replay passed one exact result and 14 denials");
    }
}
