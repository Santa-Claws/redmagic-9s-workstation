package org.redmagicworkstation.pixelshare;

import static org.junit.Assert.*;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Parcel;
import org.robolectric.shadows.ShadowBinder;
import java.security.MessageDigest;
import java.util.List;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=36, manifest=Config.NONE)
public class DestinationTest {
    static final String ACTION = "test.synthetic.Import";
    static final String PKG = Destination.PACKAGE;
    final PackageInfo pkg = new PackageInfo();
    final Signature first = new Signature(new byte[]{1}), other = new Signature(new byte[]{2});
    final Context ctx = RuntimeEnvironment.getApplication();
    Destination dest;
    ResolveInfo hit;
    Uri copy;
    final byte[] reviewed = {7};
    CopyProvider provider;

    ResolveInfo handler(String name) {
        ResolveInfo match = new ResolveInfo();
        ActivityInfo a = match.activityInfo = new ActivityInfo();
        a.name = name;
        a.enabled = a.exported = true;
        a.packageName = PKG;
        a.applicationInfo = new ApplicationInfo(pkg.applicationInfo);
        return match;
    }

    @Before public void init() throws Exception {
        dest = new Destination(MessageDigest.getInstance("SHA-256").digest(first.toByteArray()), ACTION);
        pkg.packageName = PKG;
        pkg.signingInfo = new SigningInfo();
        Shadows.shadowOf(pkg.signingInfo).setSignatures(new Signature[]{first});
        ApplicationInfo a = pkg.applicationInfo = new ApplicationInfo();
        a.packageName = PKG;
        a.uid = 10333;
        a.enabled = true;
        a.flags = ApplicationInfo.FLAG_INSTALLED;
        hit = handler(ACTION);
        copy = CopyProvider.publish(ctx, reviewed);
        provider = Robolectric.buildContentProvider(CopyProvider.class).create().get();
    }

    @After public void clear() { CopyProvider.stop(ctx, copy); }

    @Test public void probeCarriesNothing() {
        Intent probe = Destination.probe();
        assertNull(probe.getData());
        assertNull(probe.getClipData());
        assertNull(probe.getExtras());
        assertEquals(0, probe.getFlags());
        assertEquals(PKG, probe.getPackage());
        assertEquals(Intent.ACTION_CHOOSER, ShareActivity.outgoing(copy).getAction());
    }

    void lookup() throws Exception {
        PackageManager pm = ctx.getPackageManager();
        Shadows.shadowOf(pm).installPackage(pkg);
        hit.isDefault = true;
        Shadows.shadowOf(pm).addResolveInfoForIntent(Destination.probe(), hit);
        Intent out = dest.prepare(ctx, reviewed);
        assertNotNull(out);
        copy = out.getClipData().getItemAt(0).getUri();
        assertEquals(new ComponentName(PKG, ACTION), out.getComponent());
    }

    @Test public void directReadOnlyParcel() {
        Intent direct = dest.explicit(ctx, pkg, List.of(handler("test.synthetic.Edit"), hit), reviewed);
        copy = direct.getClipData().getItemAt(0).getUri();
        Parcel parcel = Parcel.obtain();
        try {
            direct.writeToParcel(parcel, 0);
            parcel.setDataPosition(0);
            Intent out = Intent.CREATOR.createFromParcel(parcel);
            assertEquals(new ComponentName(PKG, ACTION), out.getComponent());
            assertEquals(PKG, out.getPackage());
            assertEquals(Intent.ACTION_SEND, out.getAction());
            assertEquals("image/png", out.getType());
            assertEquals(Intent.FLAG_GRANT_READ_URI_PERMISSION, out.getFlags());
            assertNull(out.getData());
            assertNull(out.getSelector());
            assertEquals(1, out.getExtras().size());
            assertEquals(copy, out.getParcelableExtra(Intent.EXTRA_STREAM, Uri.class));
            assertEquals(1, out.getClipData().getItemCount());
            ClipData.Item item = out.getClipData().getItemAt(0);
            assertEquals(copy, item.getUri());
            assertNull(item.getIntent());
            assertNull(item.getText());
        } finally { parcel.recycle(); }
    }

    @Test public void rejectUnreviewedSignerEvenWithHistory() {
        Shadows.shadowOf(pkg.signingInfo).setSignatures(new Signature[]{other});
        Shadows.shadowOf(pkg.signingInfo).setPastSigningCertificates(new Signature[]{first, other});
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
        Shadows.shadowOf(pkg.signingInfo).setSignatures(new Signature[]{first, other});
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
        pkg.signingInfo = null;
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
    }

    @Test public void callerAndPackageBoundaries() {
        assertTrue(dest.accepts(pkg, 10333));
        assertFalse(dest.accepts(pkg, 10334));
        pkg.applicationInfo.uid = 1010333;
        assertFalse(dest.accepts(pkg, 1010333));
        pkg.applicationInfo.uid = 10333;
        pkg.sharedUserId = "shared";
        assertFalse(dest.accepts(pkg, 10333));
        pkg.sharedUserId = null;
        pkg.packageName = "test.lookalike";
        assertFalse(dest.accepts(pkg, 10333));
    }

    @Test public void wrongDestination() {
        assertNull(dest.explicit(ctx, pkg, List.of(), reviewed));
        assertNull(dest.explicit(ctx, pkg, List.of(handler("test.synthetic.Edit")), reviewed));
        assertNull(dest.explicit(ctx, pkg, List.of(hit, hit), reviewed));
        hit.activityInfo.packageName = "test.lookalike";
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
        hit = handler(ACTION);
        hit.activityInfo.applicationInfo.uid++;
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
        hit = handler(ACTION);
        hit.activityInfo.exported = false;
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
        hit = handler(ACTION);
        hit.activityInfo.targetActivity = "test.alias";
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
        hit = handler(ACTION);
        pkg.applicationInfo.flags |= ApplicationInfo.FLAG_SUSPENDED;
        assertNull(dest.explicit(ctx, pkg, List.of(hit), reviewed));
    }

    void caller(int uid, String name) {
        ShadowBinder.setCallingUid(uid);
        Shadows.shadowOf(provider).setCallingPackage(name);
    }

    void denied() {
        assertFalse(provider.allows(copy));
        assertNull(provider.getType(copy));
        assertNull(provider.query(copy, null, null, null, null));
        assertThrows(java.io.FileNotFoundException.class, () -> provider.openFile(copy, "r"));
    }

    @Test public void providerCaller() throws Exception {
        lookup();
        caller(10333, PKG);
        assertTrue(provider.allows(copy));
        assertEquals("image/png", provider.getType(copy));
        assertThrows(java.io.FileNotFoundException.class, () -> provider.openFile(copy, "rw"));
        caller(10334, PKG);
        denied();
        caller(10334, "test.forward");
        denied();
        caller(10333, "test.lookalike");
        denied();
        caller(10333, "");
        denied();
        caller(10333, null);
        denied();
    }

    @Test public void sameUidSignerReplacement() throws Exception {
        lookup();
        caller(10333, PKG);
        assertTrue(provider.allows(copy));
        pkg.signingInfo = new SigningInfo();
        Shadows.shadowOf(pkg.signingInfo).setSignatures(new Signature[]{other});
        Shadows.shadowOf(ctx.getPackageManager()).installPackage(pkg);
        denied();
    }

    @Test public void staleLookup() throws Exception {
        lookup();
        caller(10333, PKG);
        assertTrue(provider.allows(copy));
        Shadows.shadowOf(ctx.getPackageManager()).removePackage(PKG);
        denied();
    }

    @Test public void movedPackage() throws Exception {
        lookup();
        caller(10333, PKG);
        assertTrue(provider.allows(copy));
        pkg.applicationInfo.uid = 10334;
        Shadows.shadowOf(ctx.getPackageManager()).installPackage(pkg);
        denied();
        caller(10334, PKG);
        denied();
    }

    @Test public void chooserAndTokenLifetime() throws Exception {
        caller(10334, "test.chooser");
        assertTrue(provider.allows(copy));
        Uri old = copy;
        lookup();
        assertFalse(provider.allows(old));
        denied();
        caller(10333, PKG);
        assertTrue(provider.allows(copy));
        assertFalse(provider.allows(Uri.parse("content://media/picker/0/test")));
        CopyProvider.stop(ctx, copy);
        denied();
        copy = CopyProvider.publish(ctx, reviewed);
        caller(10334, "test.chooser");
        assertTrue(provider.allows(copy));
        assertEquals(Intent.ACTION_CHOOSER, ShareActivity.outgoing(copy).getAction());
    }
}
