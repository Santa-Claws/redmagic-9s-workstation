package org.redmagicworkstation.pixellab;

import static org.junit.Assert.*;
import static org.redmagicworkstation.pixellab.Trial.*;
import android.content.*;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.*;
import android.system.ErrnoException;
import android.system.OsConstants;
import org.robolectric.shadows.ShadowSystemClock;
import java.util.concurrent.TimeUnit;
import java.io.*;
import java.util.*;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=36, manifest=Config.NONE)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public class LiveTest {
    final String id = UUID.randomUUID().toString();
    final Uri uri = token(id);
    final Context ctx = RuntimeEnvironment.getApplication();

    @Test public void sample() throws Exception {
        Bitmap bitmap = Pixels.decode(new ByteArrayInputStream(Sample.input()));
        byte[] png = Pixels.encode(bitmap);
        Sample.verify(new ByteArrayInputStream(png));
        assertThrows(IOException.class, () -> Sample.verify(new ByteArrayInputStream(Sample.input())));
        byte[] trailer = Arrays.copyOf(png, png.length + 1);
        assertThrows(IOException.class, () -> Sample.verify(new ByteArrayInputStream(trailer)));
        for (int i = 0; i < png.length; i++) {
            png[i] ^= 1;
            assertThrows(IOException.class, () -> Sample.verify(new ByteArrayInputStream(png)));
            png[i] ^= 1;
        }
        bitmap.setPixel(0, 0, 0xffff00ff);
        byte[] wrong = Pixels.encode(bitmap);
        assertThrows(IOException.class, () -> Sample.verify(new ByteArrayInputStream(wrong)));
    }

    @Test public void stale() throws Exception {
        Uri u = CopyProvider.publish(ctx, new byte[]{1,2,3});
        CopyProvider.Read read = new CopyProvider.Read(u);
        assertEquals(3, read.onGetSize());
        assertEquals(u, token(u.getLastPathSegment()));
        CopyProvider.stop(ctx, u);
        assertEquals(-1, CopyProvider.size(u));
        assertThrows(android.system.ErrnoException.class, () -> read.onGetSize());
        assertThrows(FileNotFoundException.class, () -> new CopyProvider().openFile(u, "r"));
    }

    @Test public void sender() {
        assertTrue(caller(DONOR, DONOR, DONOR, 10001, 10001));
        assertFalse(caller(DONOR, READER, DONOR, 10001, 10001));
        assertFalse(caller(DONOR, DONOR, null, 10001, 10001));
        assertFalse(caller(DONOR, DONOR, DONOR, 10001, 10002));
        assertTrue(Robolectric.buildActivity(Reader.class).create().get().isFinishing());
        assertTrue(Robolectric.buildActivity(Witness.class).create().get().isFinishing());
    }

    @Test public void denial() throws Exception {
        assertTrue(denied(() -> {throw new SecurityException();}));
        assertFalse(denied(() -> null));
        assertThrows(IOException.class, () -> denied(() -> {throw new FileNotFoundException();}));
        boolean[] closed = {false};
        assertFalse(denied(() -> () -> closed[0] = true));
        assertTrue(closed[0]);
    }

    Intent share(Uri u) {
        Intent i = new Intent(Intent.ACTION_SEND).setType("image/png")
                .putExtra(Intent.EXTRA_STREAM, u).addFlags(READ);
        i.setClipData(new ClipData(null, new String[]{CopyProvider.MIME}, new ClipData.Item(u)));
        return i;
    }

    @Test public void readerScope() {
        assertEquals(uri, Reader.incoming(share(uri)));
        Intent wrongMime = share(uri);
        wrongMime.setClipData(ClipData.newRawUri(null, uri));
        assertThrows(RuntimeException.class, () -> Reader.incoming(wrongMime));
        for (int flags : new int[]{0, WRITE, READ|WRITE, READ|Intent.FLAG_GRANT_PREFIX_URI_PERMISSION,
                READ|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION}) {
            assertThrows(RuntimeException.class, () -> Reader.incoming(share(uri).setFlags(flags)));
        }
        for (String s : new String[]{uri + "?extra", uri + "#fragment", uri + "/" + id,
                "content://other/" + id, "content://" + ROOT + ".copy/abc"}) {
            assertThrows(RuntimeException.class, () -> Reader.incoming(share(Uri.parse(s))));
        }
        Intent i = share(uri);
        i.getClipData().addItem(new ClipData.Item(uri));
        assertThrows(RuntimeException.class, () -> Reader.incoming(i));
        assertThrows(RuntimeException.class, () -> Reader.incoming(share(uri)
                .putExtra(Intent.EXTRA_STREAM, Uri.EMPTY)));
    }

    @Test public void witnessScope() {
        Intent i = new Intent().putExtra("token", id);
        assertEquals(uri, Witness.probe(i));
        assertThrows(RuntimeException.class, () -> Witness.probe(new Intent(i).setData(uri)));
        assertThrows(RuntimeException.class, () -> Witness.probe(new Intent(i).addFlags(READ)));
        assertThrows(RuntimeException.class, () -> Witness.probe(new Intent(i).putExtra("other", uri)));
        i.setClipData(ClipData.newRawUri(null, uri));
        assertThrows(RuntimeException.class, () -> Witness.probe(i));
    }

    @Test public void providerDeadlineWithoutHandler() throws Exception {
        assertEquals(120000, CopyProvider.TTL);
        Uri u = CopyProvider.publish(ctx, new byte[]{7});
        try {
            CopyProvider.Read held = new CopyProvider.Read(u);
            // Advance elapsed time only. The paused main looper cannot run stop().
            ShadowSystemClock.advanceBy(CopyProvider.TTL - 1, TimeUnit.MILLISECONDS);
            assertEquals(1, CopyProvider.size(u));
            assertEquals(1, held.onRead(0, 1, new byte[1]));
            ShadowSystemClock.advanceBy(1, TimeUnit.MILLISECONDS);
            assertEquals(-1, CopyProvider.size(u));
            assertEquals(OsConstants.ENOENT, assertThrows(ErrnoException.class,
                    () -> held.onRead(0, 1, new byte[1])).errno);
            assertThrows(FileNotFoundException.class, () -> new CopyProvider().openFile(u, "r"));
        } finally {
            CopyProvider.stop(ctx, u);
        }
    }

    @Test public void expiryIsExplicit() {
        assertFalse(Donor.timed(new Intent()));
        assertTrue(Donor.timed(new Intent().putExtra("trial", "expiry")));
        assertThrows(IllegalStateException.class, () ->
                Donor.timed(new Intent().putExtra("trial", "other")));
    }

    @Test public void distinguishRetainedBytesAndErrors() {
        assertEquals(HELD_BYTES, Reader.observe(() -> 1));
        assertEquals(HELD_EOF, Reader.observe(() -> 0));
        assertThrows(IllegalStateException.class, () -> Reader.observe(() -> -1));
        assertEquals(HELD_IO, Reader.observe(() -> { throw new IOException(); }));
        assertEquals(HELD_IO, Reader.observe(() -> { throw new ErrnoException("read", OsConstants.EIO); }));
        for (int errno : new int[]{OsConstants.ENOENT, OsConstants.EACCES, OsConstants.EPERM}) {
            assertEquals(HELD_DENIED, Reader.observe(() -> { throw new ErrnoException("read", errno); }));
        }
        for (boolean timed : new boolean[]{false,true}) {
            String prefix = (timed ? "EXPIRY" : "REVOKE") + "_FRESH_DENIED_HELD_";
            assertEquals(prefix + "BYTES", outcome(timed, HELD_BYTES));
            assertEquals(prefix + "DENIED", outcome(timed, HELD_DENIED));
            assertEquals(prefix + "EOF", outcome(timed, HELD_EOF));
            assertEquals(prefix + "IO", outcome(timed, HELD_IO));
            assertThrows(IllegalStateException.class, () -> outcome(timed, -1));
            assertThrows(IllegalStateException.class, () -> outcome(timed, 0));
        }
    }
}
