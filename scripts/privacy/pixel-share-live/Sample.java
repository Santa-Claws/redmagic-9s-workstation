package org.redmagicworkstation.pixellab;

import java.io.*;
import java.util.Arrays;
import java.util.Base64;
import java.util.zip.CRC32;
import java.util.zip.Inflater;

/** Independent oracle for a single PNG, including the exact pixel rows after compositing. */
final class Sample {
    // 3x2 RGBA, tEXt Comment, RGB primaries, hidden RGB, half-transparent black, black.
    static byte[] input() {
        return Base64.getDecoder().decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAMAAAACCAYAAACddGYaAAAAG3RFWHRDb21tZW50AHN5bnRoZXRpYy1w"
                + "aXhlbC1sYWLYF2vgAAAAH0lEQVR4nGP4z8DwHwwZ/v9nEDIJY2BgYGhgYGD4DwB7lwgW+IprbgAAAABJRU5ErkJggg==");
    }

    private static byte[] chunk(DataInputStream in, int type) throws IOException {
        int length = in.readInt();
        if (length < 0 || length > 256) throw new IOException();
        byte[] data = new byte[length];
        if (in.readInt() != type) throw new IOException();
        in.readFully(data);
        CRC32 crc = new CRC32();
        for (int i = 24; i >= 0; i -= 8) crc.update(type >>> i);
        crc.update(data);
        if (in.readInt() != (int) crc.getValue()) throw new IOException();
        return data;
    }

    static void verify(InputStream source) throws Exception {
        DataInputStream in = new DataInputStream(source);
        if (in.readLong() != 0x89504e470d0a1a0aL
                || !Arrays.equals(chunk(in, 0x49484452), new byte[]{0,0,0,3,0,0,0,2,8,2,0,0,0}))
            throw new IOException();
        byte[] payload = chunk(in, 0x49444154);
        if (chunk(in, 0x49454e44).length != 0 || in.read() != -1) throw new IOException();
        Inflater z = new Inflater();
        try {
            z.setInput(payload);
            byte[] rows = new byte[21]; // one surplus byte to reject overlong output
            int n = z.inflate(rows);
            if (n != 20 || !z.finished() || z.getRemaining() != 0 || !Arrays.equals(rows, new byte[]{
                     0,-1,0,0, 0,-1,0, 0,0,-1,
                     0,-1,-1,-1, 127,127,127, 0,0,0, 0})) throw new IOException();
        } finally {
            z.end();
        }
    }
}
