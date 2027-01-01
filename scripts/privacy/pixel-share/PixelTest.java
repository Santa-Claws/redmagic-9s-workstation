package org.redmagicworkstation.pixelshare;

import static org.junit.Assert.*;
import android.content.*;
import android.content.pm.*;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.net.Uri;
import android.view.ViewGroup;
import android.widget.Button;
import android.provider.MediaStore;
import android.os.*;
import android.provider.OpenableColumns;
import android.system.ErrnoException;
import java.io.*;
import java.util.concurrent.TimeUnit;
import java.util.zip.CRC32;
import javax.imageio.ImageIO;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.*;
import org.robolectric.shadows.ShadowSystemClock;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=36, manifest=Config.NONE)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public class PixelTest {
    static final int READ = Intent.FLAG_GRANT_READ_URI_PERMISSION;
    static final Uri SOURCE = Uri.parse("content://media/picker/0/com.android.providers.media.photopicker/media/4");
    final Context ctx = RuntimeEnvironment.getApplication();
    final CopyProvider provider = new CopyProvider();
    Uri copy;

    @Before public void init() {
        assertEquals(36, Build.VERSION.SDK_INT);
        copy = CopyProvider.publish(ctx, new byte[]{5,4,3,2,1});
    }
    @After public void clear() { CopyProvider.stop(ctx, copy); }

    static Intent result(Uri uri) {
        Intent intent = new Intent().setData(uri).addFlags(READ | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        intent.setClipData(ClipData.newRawUri("synthetic", uri));
        return intent;
    }

    @Test public void localOnly() {
        assertEquals(SOURCE, ShareActivity.selected(result(SOURCE)));
        assertNull(ShareActivity.selected(null));
        for (String altered : new String[]{"/child", "?q", "#frag", "%2Fchild"})
            assertNull(ShareActivity.selected(result(Uri.parse(SOURCE + altered))));
        assertNull(ShareActivity.selected(result(Uri.parse(SOURCE.toString().replace("/0/", "/10/")))));
        assertNull(ShareActivity.selected(result(Uri.parse(SOURCE.toString().replace("android", "cloud")))));
    }

    @Test public void oneReadOnly() {
        Intent duplicate = result(SOURCE);
        duplicate.getClipData().addItem(new ClipData.Item(SOURCE));
        assertNull(ShareActivity.selected(duplicate));
        assertNull(ShareActivity.selected(result(copy).setData(SOURCE)));
        assertNull(ShareActivity.selected(result(SOURCE).addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION)));
        assertNull(ShareActivity.selected(result(SOURCE).addFlags(Intent.FLAG_GRANT_PREFIX_URI_PERMISSION)));
        assertNull(ShareActivity.selected(result(SOURCE).setFlags(0)));
    }

    @Test public void onlyCopyThroughChooserParcel() {
        Intent original = ShareActivity.outgoing(copy);
        Parcel p = Parcel.obtain();
        try {
            original.writeToParcel(p, 0);
            p.setDataPosition(0);
            Intent chooser = Intent.CREATOR.createFromParcel(p);
            assertEquals(Intent.ACTION_CHOOSER, chooser.getAction());
            Intent inner = chooser.getParcelableExtra(Intent.EXTRA_INTENT, Intent.class);
            assertNotNull(inner);
            assertEquals(Intent.ACTION_SEND, inner.getAction());
            assertEquals("image/png", inner.getType());
            assertEquals(1, inner.getExtras().size());
            assertEquals(copy, inner.getParcelableExtra(Intent.EXTRA_STREAM, Uri.class));
            for (Intent value : new Intent[]{chooser, inner}) {
                assertNull(value.getData());
                assertEquals(READ, value.getFlags() & (READ | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                    | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION));
                assertEquals(1, value.getClipData().getItemCount());
                ClipData.Item item = value.getClipData().getItemAt(0);
                assertEquals(copy, item.getUri());
                assertNull(item.getIntent());
                assertNull(item.getText());
            }
        } finally { p.recycle(); }
    }

    @Test public void onlyOpaquePixels() throws Exception {
        int[] argb = {0xff112233, 0x00abcdef, 0x80000000, 0xffee4455};
        Bitmap b = Bitmap.createBitmap(argb, 2, 2, Bitmap.Config.ARGB_8888);
        byte[] encoded = Pixels.encode(b);
        try (DataInputStream data = new DataInputStream(new ByteArrayInputStream(encoded))) {
            assertEquals(0x89504e470d0a1a0aL, data.readLong());
            for (String expected : new String[]{"IHDR", "IDAT", "IEND"}) {
                int n = data.readInt();
                byte[] chunk = data.readNBytes(n + 4);
                assertEquals(expected, new String(chunk, 0, 4, java.nio.charset.StandardCharsets.US_ASCII));
                CRC32 crc = new CRC32();
                crc.update(chunk);
                assertEquals((int) crc.getValue(), data.readInt());
            }
            assertEquals(-1, data.read());
        }
        ImageIO.setUseCache(false);
        var check = ImageIO.read(new ByteArrayInputStream(encoded));
        assertFalse(check.getColorModel().hasAlpha());
        assertArrayEquals(new int[]{0xff112233, 0xffffffff, 0xff7f7f7f, 0xffee4455},
                check.getRGB(0, 0, 2, 2, null, 0, 2));
    }

    @Test public void embeddedCommentDropped() throws Exception {
        byte[] plain = Pixels.encode(Bitmap.createBitmap(
                new int[]{0xff00aa00}, 1, 1, Bitmap.Config.ARGB_8888));
        byte[] comment = "tEXtComment\0synthetic-tag".getBytes(java.nio.charset.StandardCharsets.US_ASCII);
        CRC32 crc = new CRC32();
        crc.update(comment);
        // Add a valid ancillary chunk before IDAT, preserving all visible pixels.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream stream = new DataOutputStream(bytes);
        stream.write(plain, 0, 33);
        stream.writeInt(comment.length-4);
        stream.write(comment);
        stream.writeInt((int) crc.getValue());
        stream.write(plain, 33, plain.length-33);
        byte[] tagged = bytes.toByteArray();
        Bitmap preview = android.graphics.BitmapFactory.decodeByteArray(tagged, 0, tagged.length);
        assertNotNull(preview);
        assertArrayEquals(plain, Pixels.encode(preview));
    }

    @Test public void sizeBounds() {
        assertThrows(IOException.class, () -> Pixels.decode(new ByteArrayInputStream(new byte[0])));
        assertThrows(IOException.class, () -> Pixels.decode(new ByteArrayInputStream(new byte[Pixels.LIMIT+1])));
        assertThrows(IOException.class, () -> Pixels.encode(
                Bitmap.createBitmap(Pixels.EDGE + 1, 1, Bitmap.Config.ARGB_8888)));
    }

    @Test public void metadataAndMode() throws Exception {
        try (Cursor c = provider.query(copy,
                new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE, "_data"}, null, null, null)) {
            assertTrue(c.moveToFirst());
            assertEquals("image.png", c.getString(0));
            assertEquals(5, c.getInt(1));
            assertTrue(c.isNull(2));
            assertFalse(c.moveToNext());
        }
        assertNull(provider.getTypeAnonymous(copy));
        for (String mode : new String[]{"w", "rw", "rwt", ""})
            assertThrows(FileNotFoundException.class, () -> provider.openFile(copy, mode));
        for (Uri uri : new Uri[]{SOURCE, Uri.parse(copy+"/child"), Uri.parse(copy+"?extra")}) {
            assertNull(provider.query(uri, null, null, null, null));
            assertThrows(FileNotFoundException.class, () -> provider.openFile(uri, "r"));
        }
    }

    @Test public void proxyBoundsAndEarlyStop() throws Exception {
        var fd = new CopyProvider.Read(copy);
        assertEquals(5, fd.onGetSize());
        byte[] bytes = new byte[4];
        assertEquals(3, fd.onRead(2, 4, bytes));
        assertArrayEquals(new byte[]{3,2,1,0}, bytes);
        assertEquals(0, fd.onRead(Long.MAX_VALUE, 4, bytes));
        assertThrows(ErrnoException.class, () -> fd.onRead(-1, 4, bytes));
        assertThrows(ErrnoException.class, () -> fd.onRead(0, 5, bytes));
        CopyProvider.stop(ctx, copy);
        assertThrows(ErrnoException.class, () -> fd.onRead(0, 1, bytes));
    }

    @Test public void elapsedExpiryBeforeHandler() throws Exception {
        var fd = new CopyProvider.Read(copy);
        ShadowSystemClock.advanceBy(CopyProvider.TTL-1, TimeUnit.MILLISECONDS);
        assertEquals(5, fd.onGetSize());
        ShadowSystemClock.advanceBy(1, TimeUnit.MILLISECONDS);
        assertThrows(ErrnoException.class, fd::onGetSize);
        assertNull(provider.getType(copy));
    }

    @Test public void staleTimerCannotRevokeReplacement() throws Exception {
        Uri first = copy;
        var old = new CopyProvider.Read(first);
        ShadowSystemClock.advanceBy(1000, TimeUnit.MILLISECONDS);
        copy = CopyProvider.publish(ctx, new byte[]{4});
        assertNotEquals(copy, first);
        assertThrows(ErrnoException.class, old::onGetSize);
        Shadows.shadowOf(Looper.getMainLooper()).idleFor(CopyProvider.TTL-1000, TimeUnit.MILLISECONDS);
        assertEquals(1, CopyProvider.size(copy));
        Shadows.shadowOf(Looper.getMainLooper()).idleFor(1000, TimeUnit.MILLISECONDS);
        assertEquals(-1, CopyProvider.size(copy));
    }

    @Test public void launchCannotInjectContent() {
        Intent malicious = new Intent(ctx, ShareActivity.class).setAction(Intent.ACTION_SEND)
                .putExtra(Intent.EXTRA_STREAM, SOURCE).setDataAndType(SOURCE, "image/png");
        try (var controller = Robolectric.buildActivity(ShareActivity.class, malicious).setup()) {
            ShareActivity page = controller.get();
            assertFalse(page.isFinishing());
            assertNull(Shadows.shadowOf(page).getNextStartedActivity());
            page.onActivityResult(1, android.app.Activity.RESULT_OK, result(SOURCE));
            assertTrue(page.isFinishing());
            assertNull(Shadows.shadowOf(page).getNextStartedActivity());
        }
    }

    @Test public void pickerCancellation() {
        try (var controller = Robolectric.buildActivity(ShareActivity.class).setup()) {
            ShareActivity page = controller.get();
            controller.windowFocusChanged(true);
            String pkg = "com.android.providers.media.module";
            Intent picker = new Intent(MediaStore.ACTION_PICK_IMAGES).setPackage(pkg).setType("image/*");
            ResolveInfo info = new ResolveInfo();
            info.isDefault = true;
            info.activityInfo = new ActivityInfo();
            info.activityInfo.name = pkg + ".SyntheticPicker";
            info.activityInfo.packageName = pkg;
            info.activityInfo.applicationInfo = new ApplicationInfo();
            info.activityInfo.applicationInfo.packageName = pkg;
            info.activityInfo.applicationInfo.flags = ApplicationInfo.FLAG_SYSTEM;
            Shadows.shadowOf(page.getPackageManager()).addResolveInfoForIntent(picker, info);
            ViewGroup layout = (ViewGroup) page.<ViewGroup>findViewById(android.R.id.content).getChildAt(0);
            Button next = (Button) layout.getChildAt(2);
            assertTrue(next.getFilterTouchesWhenObscured());
            assertTrue(next.performClick());
            Intent launched = Shadows.shadowOf(page).getNextStartedActivity();
            assertNotNull(launched);
            assertEquals(MediaStore.ACTION_PICK_IMAGES, launched.getAction());
            assertEquals(pkg, launched.getComponent().getPackageName());
            assertEquals("image/*", launched.getType());
            page.onActivityResult(1, android.app.Activity.RESULT_CANCELED, null);
            assertTrue(page.isFinishing());
            assertNull(Shadows.shadowOf(page).getNextStartedActivity());
        }
    }
}
