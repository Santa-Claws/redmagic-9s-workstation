package org.redmagicworkstation.pickervm;

import static org.junit.Assert.*;
import static org.redmagicworkstation.pickervm.Gate.*;
import android.content.*;
import android.graphics.BitmapFactory;
import android.net.Uri;
import java.io.*;
import java.util.*;
import org.junit.Test;
import org.redmagicworkstation.pixelshare.SenderProbe;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=36, manifest=Config.NONE)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public class VmTest {
    @Test public void cuttlefishOnly() {
        String p = "aosp_cf_x86_64_only_phone", d = "vsoc_x86_64_only";
        assertTrue(vm(36, "userdebug", "cutf_cvm", p, d));
        assertFalse(vm(35, "userdebug", "cutf_cvm", p, d));
        assertFalse(vm(36, "user", "cutf_cvm", p, d));
        assertFalse(vm(36, "userdebug", "ranchu", p, d));
        assertFalse(vm(36, "userdebug", "cutf_cvm", p, "other"));
        assertFalse(vm(36, "userdebug", "cutf_cvm", "other", d));
    }

    @Test public void verifiedCleanup() throws Exception {
        for (int i = 0; i < 2; i++) {
            byte[] marker = Donor.marker(i);
            assertEquals(i == 0 ? 3 : 64, BitmapFactory.decodeByteArray(marker, 0, marker.length).getWidth());
            String[] row = { DONOR, i == 0 ? "RGB.png" : "Minus.png", "Pictures/TiroPickerVM/",
                    "image/png", "0" };
            assertTrue(Donor.matches(i, row, new ByteArrayInputStream(marker)));
            for (int j = 0; j < row.length; j++) {
                String[] wrong = row.clone();
                wrong[j] += "x";
                assertFalse(Donor.matches(i, wrong, new ByteArrayInputStream(marker)));
            }
            assertFalse(Donor.matches(i, row, new ByteArrayInputStream(Donor.marker(1 - i))));
            assertFalse(Donor.matches(i, row, new ByteArrayInputStream(Arrays.copyOf(marker, marker.length+1))));
            marker[0] ^= 1;
            assertFalse(Donor.matches(i, row, new ByteArrayInputStream(marker)));
        }
    }

    @Test public void oneBoundedSession() {
        Intent i = new Intent().putExtra("rgb", 1L).putExtra("minus", 2L);
        Arm.Session s = new Arm.Session(i, 50);
        s.consume(50 + LIMIT - 1);
        assertThrows(IllegalStateException.class, () -> s.consume(50 + LIMIT - 1));
        assertThrows(IllegalStateException.class, () -> new Arm.Session(i, 50).consume(50 + LIMIT));
        assertThrows(IllegalStateException.class, () -> new Arm.Session(new Intent(i).addFlags(READ), 1));
        assertThrows(IllegalStateException.class, () -> new Arm.Session(new Intent(i).setData(COLLECTION), 1));
        assertThrows(IllegalStateException.class, () -> new Arm.Session(new Intent(i).putExtra("rgb", 2L), 1));
        assertThrows(IllegalStateException.class, () -> new Arm.Session(new Intent(i).putExtra("rgb", 0L), 1));
        assertArrayEquals(new Uri[]{
            Uri.parse("content://media/external_primary/images/media/2"),
            Uri.parse("content://media/picker/0/com.android.providers.media.photopicker/media/2")
        }, Receive.targets(2));
    }

    private Intent send(Uri u) {
        return SenderProbe.outgoing(u).getParcelableExtra(Intent.EXTRA_INTENT, Intent.class);
    }

    @Test public void actualSenderMatchesFixture() throws Exception {
        Uri[] pair = Receive.targets(23);
        assertNull(SenderProbe.selected(pair[0]));
        assertEquals(pair[1], SenderProbe.selected(pair[1]));
        Sample.verify(new ByteArrayInputStream(SenderProbe.encode(Donor.marker(0))));
        byte[] wrong = SenderProbe.encode(Donor.marker(1));
        assertThrows(IOException.class, () -> Sample.verify(new ByteArrayInputStream(wrong)));
    }

    @Test public void restrictDeliveredCopy() {
        Uri u = Uri.parse("content://" + AUTH + "/" + UUID.randomUUID());
        assertEquals(u, Receive.incoming(send(u)));
        for (Uri other : Receive.targets(2))
            assertThrows(IllegalStateException.class, () -> Receive.incoming(send(other)));
        assertThrows(IllegalStateException.class, () -> Receive.incoming(send(u).addFlags(WRITE)));
        assertThrows(IllegalStateException.class, () -> Receive.incoming(send(u).putExtra(Intent.EXTRA_TEXT, "x")));
        assertThrows(IllegalStateException.class, () -> Receive.incoming(send(u).putExtra(Intent.EXTRA_STREAM, COLLECTION)));
        Intent two = send(u);
        two.getClipData().addItem(new ClipData.Item(COLLECTION));
        assertThrows(IllegalStateException.class, () -> Receive.incoming(two));
    }
}
