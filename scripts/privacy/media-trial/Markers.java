package org.redmagicworkstation.media;

import java.io.InputStream;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;

enum Markers {
    GREEN("GreenPlus", "864eeee4d3c893f87c16a0652239b86ef06e2355a8d6e308dd034032a5ee6d2f",
            "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAXUlEQVR42u3WwQkAIAwDwD4dzildtK4gtCCFC/mH+yXW2Y3Nh/QuBgAAAAAAAAAAAAAAAAAAAAAAwEhADg8AAAAAAAAAQAXgjQIAAAAAAAAAAAAAAAAAAAAAAHwAXPcAZ5cSDkWrAAAAAElFTkSuQmCC"),
    ORANGE("OrangeMinus", "3dcba35ddfc8fc72027b167b2cee309680b58181c250d1e88e4053757d2838c4",
            "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAVUlEQVR42u3WwQkAQAgDQd/Wa/93RQhCYMI2ML/Um46uAAAAAAAAAAAAAAAAAAAAAAAAMgHhAwAAAAAAAABYAbxRAAAAAAAAAAAAAAAAAAAAAACA+z6p4lGlO+0x/QAAAABJRU5ErkJggg==");

    final String file;
    final byte[] bytes;
    private final String hash;

    Markers(String label, String hash, String encoded) {
        file = "TiroTrial" + label + ".png";
        this.hash = hash;
        bytes = Base64.getDecoder().decode(encoded);
    }

    boolean matches(InputStream input) throws Exception {
        // No image decoding of input. Read the expected byte count plus one EOF probe.
        byte[] data = input.readNBytes(bytes.length + 1);
        if (!Arrays.equals(data, bytes)) return false;
        ByteBuffer png = ByteBuffer.wrap(data);
        if (png.getInt(16) != 64 || png.getInt(20) != 64) return false;
        StringBuilder hex = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(data)) {
            hex.append(Integer.toHexString(256 + (b & 255)).substring(1));
        }
        return hex.toString().equals(hash);
    }

    static final String FOLDER = "Pictures/TiroTrial/";

    boolean owned(String owner, String title, String folder, String mime, String pending) {
        return "org.redmagicworkstation.media.producer".equals(owner) && file.equals(title)
                && FOLDER.equals(folder) && "image/png".equals(mime) && "0".equals(pending);
    }

    static boolean localPicker(String uri) {
        return uri != null && uri.matches(
                "content://media/picker/0/com[.]android[.]providers[.]media[.]photopicker/media/[1-9][0-9]{0,18}");
    }
}
