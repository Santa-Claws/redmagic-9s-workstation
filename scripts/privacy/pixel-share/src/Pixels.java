package org.redmagicworkstation.pixelshare;

import android.graphics.Bitmap;
import android.graphics.ColorSpace;
import android.graphics.ImageDecoder;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.zip.CRC32;
import java.util.zip.DeflaterOutputStream;

/** Only opaque pixels and dimensions enter the outbound encoder. */
final class Pixels {
    static final int EDGE = 1440;
    static final int LIMIT = 12 * 1024 * 1024;

    static Bitmap decode(InputStream in) throws IOException {
        byte[] input = in.readNBytes(LIMIT + 1);
        if (input.length == 0 || input.length > LIMIT) throw new IOException();
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(input)),
                (decoder, info, source) -> {
                    String type = info.getMimeType();
                    int w = info.getSize().getWidth(), h = info.getSize().getHeight();
                    int longest = Math.max(w, h);
                    if (info.isAnimated() || !("image/jpeg".equals(type) || "image/png".equals(type))
                            || w < 1 || h < 1 || longest > 12000 || (long) w*h > 50000000L) {
                        throw new IllegalArgumentException();
                    }
                    if (longest > EDGE) decoder.setTargetSize(Math.max(1, w*EDGE/longest),
                            Math.max(1, h*EDGE/longest));
                    decoder.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
                    decoder.setTargetColorSpace(ColorSpace.get(ColorSpace.Named.SRGB));
                });
    }

    // Composite on white, including removal of RGB hidden under fully transparent pixels.
    static int white(int channel, int alpha) {
        return 255 - alpha + ((channel & 255)*alpha + 127)/255;
    }

    static byte[] encode(Bitmap image) throws IOException {
        int w = image.getWidth(), h = image.getHeight();
        if (w < 1 || h < 1 || w > EDGE || h > EDGE) throw new IOException();
        int[] pixels = new int[w];
        byte[] row = new byte[1 + 3*w];  // PNG filter 0
        ByteArrayOutputStream data = new ByteArrayOutputStream();
        try (DeflaterOutputStream z = new DeflaterOutputStream(data)) {
            for (int y = 0; y < h; y++) {
                image.getPixels(pixels, 0, w, 0, y, w, 1);
                int i = 1;
                for (int c : pixels) {
                    int a = c >>> 24;
                    row[i++] = (byte) white(c >>> 16, a);
                    row[i++] = (byte) white(c >>> 8, a);
                    row[i++] = (byte) white(c, a);
                }
                z.write(row);
            }
        }
        ByteArrayOutputStream png = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(png);
        out.writeLong(0x89504e470d0a1a0aL);
        chunk(out, "IHDR", ByteBuffer.allocate(13).putInt(w).putInt(h)
                .put((byte) 8).put((byte) 2).array());  // RGB, no palette or interlace
        chunk(out, "IDAT", data.toByteArray());
        chunk(out, "IEND", new byte[0]);
        return png.toByteArray();
    }

    private static void chunk(DataOutputStream out, String type, byte[] payload) throws IOException {
        byte[] tag = type.getBytes(java.nio.charset.StandardCharsets.US_ASCII);
        CRC32 crc = new CRC32();
        crc.update(tag);
        crc.update(payload);
        out.writeInt(payload.length);
        out.write(tag);
        out.write(payload);
        out.writeInt((int) crc.getValue());
    }
}
