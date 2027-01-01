package org.redmagicworkstation.media;

import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.util.Arrays;
import javax.imageio.ImageIO;

public final class HostTest {
    static void require(boolean value) {
        if (!value) throw new AssertionError();
    }

    public static void main(String[] args) throws Exception {
        for (Markers m : Markers.values()) {
            String owner = "org.redmagicworkstation.media.producer";
            require(m.owned(owner, m.file, Markers.FOLDER, "image/png", "0"));
            require(!m.owned(null, m.file, Markers.FOLDER, "image/png", "0"));
            require(!m.owned(owner + ".other", m.file, Markers.FOLDER, "image/png", "0"));
            require(!m.owned(owner, m.file + "1", Markers.FOLDER, "image/png", "0"));
            require(!m.owned(owner, m.file, Markers.FOLDER + "other/", "image/png", "0"));
            require(!m.owned(owner, m.file, Markers.FOLDER, "image/jpeg", "0"));
            require(!m.owned(owner, m.file, Markers.FOLDER, "image/png", "1"));
            byte[] b = m.bytes;
            require(m.matches(new ByteArrayInputStream(b)));
            BufferedImage png = ImageIO.read(new ByteArrayInputStream(b));
            require(png.getWidth() == 64 && png.getHeight() == 64);
            for (int y = 0; y < 64; y++) for (int x = 0; x < 64; x++) {
                boolean green = m == Markers.GREEN;
                boolean white = (green && x >= 26 && x < 38) || (y >= 26 && y < 38);
                require((png.getRGB(x, y) & 0xffffff) ==
                        (white ? 0xffffff : green ? 0x08a24c : 0xff740a));
            }
            for (int size : new int[] {0, 1, b.length - 1, b.length + 1, 10000}) {
                ByteArrayInputStream stream = new ByteArrayInputStream(Arrays.copyOf(b, size));
                require(!m.matches(stream));
                require(stream.available() == Math.max(0, size - b.length - 1));
            }
            for (int i = 0; i < b.length; i++) {
                byte[] bad = b.clone();
                bad[i] ^= 1;
                require(!m.matches(new ByteArrayInputStream(bad)));
            }
        }
        require(!Markers.GREEN.matches(new ByteArrayInputStream(Markers.ORANGE.bytes)));
        String good = "content://media/picker/0/com.android.providers.media.photopicker/media/17";
        require(Markers.localPicker(good));
        for (String bad : new String[] {null, "", good + "?foo", good + "#", good + "/",
                good.replace("/0/", "/1/"), good.replace("/17", "/%31"), good.replace("/17", "/0"),
                good.replace("photopicker", "other"), good.replace("content:", "file:"),
                good.replace("//media/", "//other/")}) require(!Markers.localPicker(bad));
        System.out.println("Both PNGs verified. Wrong marker, mutations, sizes and URI negatives rejected.");
    }
}
