package com.android.server.pm;

import android.app.StorageScope;
import android.content.pm.GosPackageState;
import android.ext.cscopes.ContactScopesStorage;
import com.android.modules.utils.TypedXmlPullParser;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.reflect.Proxy;
import java.util.Arrays;

public final class Fixture {
    private static int checks;

    private static void check(boolean value) {
        if (!value) throw new AssertionError("check " + (checks + 1));
        ++checks;
    }

    private static GosPackageState state(byte[] s, byte[] c) {
        return new GosPackageState(33, 123, s, c);
    }

    private static byte[] storage(int count, String path, int flags) throws IOException {
        var buf = new ByteArrayOutputStream();
        var stream = new DataOutputStream(buf);
        stream.writeByte(0);
        stream.writeByte(count);
        for (int i = 0; i < count; ++i) {
            stream.writeUTF(path);
            stream.writeShort(flags);
        }
        return buf.toByteArray();
    }

    // Each triplet supplies type, advertised count and actual number of IDs.
    private static byte[] contacts(long firstId, int... blocks) throws IOException {
        var buf = new ByteArrayOutputStream();
        var stream = new DataOutputStream(buf);
        stream.writeByte(0);
        for (int i = 0; i < blocks.length; i += 3) {
            stream.writeByte(blocks[i]);
            stream.writeInt(blocks[i + 1]);
            for (int j = 0; j < blocks[i + 2]; ++j) stream.writeLong(firstId + j);
        }
        return buf.toByteArray();
    }

    private static void badStorage(byte[] bytes) {
        var ps = state(bytes, null);
        check(StorageScope.deserializeArray(ps).length == 0);
        check(GosPackageStatePersistence.validated(ps) != ps);
    }

    private static void badContacts(byte[] bytes) {
        var ps = state(null, bytes);
        check(ContactScopesStorage.isEmpty(ps));
        check(GosPackageStatePersistence.validated(ps) != ps);
    }

    private static void badWrite(int count, String path, int flags) {
        StorageScope[] scopes = new StorageScope[count];
        Arrays.fill(scopes, new StorageScope(path, flags));
        try {
            StorageScope.serializeArray(scopes);
            throw new AssertionError("accepted invalid storage edit");
        } catch (IllegalStateException expected) {
            ++checks;
        }
    }

    private static void restored(boolean legacy, byte[] storage, byte[] contacts,
            byte[] expectedStorage, byte[] expectedContacts) throws Exception {
        String[] names = {"flags-1", "package-flags", "storage-scopes", "contact-scopes"};
        var parser = (TypedXmlPullParser) Proxy.newProxyInstance(Fixture.class.getClassLoader(),
                new Class<?>[]{TypedXmlPullParser.class}, (obj, method, args) -> {
                    return switch (method.getName()) {
                        case "getAttributeCount" -> names.length;
                        case "getAttributeName" -> names[(int) args[0]];
                        case "getAttributeInt" -> 33;
                        case "getAttributeLong" -> legacy || (int) args[0] == 1 ? 123L : 33L;
                        case "getAttributeBytesHex" -> {
                            check(args.length == 3 && args[0] == null && args[2] == null);
                            String prefix = legacy ? "GrapheneOS-" : "";
                            if (args[1].equals(prefix + names[2])) yield storage;
                            if (args[1].equals(prefix + names[3])) yield contacts;
                            throw new AssertionError("attribute");
                        }
                        default -> throw new AssertionError(method.getName());
                    };
                });
        var value = legacy ? GosPackageStatePersistence.maybeDeserializeLegacy(parser)
                           : GosPackageStatePersistence.deserialize(parser);
        check(value.flagStorage1 == 33 && value.packageFlagStorage == 123);
        check(value.storageScopes == expectedStorage && value.contactScopes == expectedContacts);
    }

    public static void main(String[] args) throws Exception {
        var empty = state(null, null);
        check(GosPackageStatePersistence.validated(empty) == empty);
        check(ContactScopesStorage.deserialize(empty).serialize() == null);
        check(StorageScope.serializeArray(StorageScope.deserializeArray(empty)) == null);

        var paths = new StorageScope[20];
        for (int i = 0; i < paths.length; ++i) {
            paths[i] = new StorageScope("/storage/emulated/0/foo " + (i / 4), i % 4);
        }
        byte[] s = StorageScope.serializeArray(paths);
        byte[] c = contacts(1L << 40, 0,25,25, 1,25,25, 2,25,25, 3,25,25);
        var both = state(s, c);
        check(GosPackageStatePersistence.validated(both) == both);
        check(Arrays.equals(paths, StorageScope.deserializeArray(both)));
        var book = ContactScopesStorage.deserialize(both);
        check(book.getCount() == 100 && Arrays.equals(c, book.serialize()));
        check(!book.add(3, 5L));
        var edits = ContactScopesStorage.deserialize(empty);
        check(!edits.add(0, 0) && !edits.add(4, 1) && !edits.add(-1, 1));
        check(edits.add(3, Long.MAX_VALUE) && edits.add(3, 1) && !edits.add(3, 1));
        byte[] ids = edits.serialize();
        check(Arrays.equals(ids, ContactScopesStorage.deserialize(state(null, ids)).serialize()));

        byte[] longPath = storage(1, "/abc" + "😀".repeat(1023), 3);
        check(StorageScope.deserializeArray(state(longPath, null)).length == 1);
        for (int i = 0; i < s.length; ++i) badStorage(Arrays.copyOf(s, i));
        byte[] single = contacts(1, 0,100,100);
        for (int i = 0; i < single.length; ++i) badContacts(Arrays.copyOf(single, i));
        badStorage(Arrays.copyOf(s, s.length + 1));
        badContacts(Arrays.copyOf(single, single.length + 1));
        badStorage(new byte[]{1, 1, 0, 2, 47, 65, 0, 1});
        badStorage(new byte[]{0, 1, -1, -1});
        badStorage(new byte[]{0, 1, 0, 3, 47, -63, -127, 0, 0}); // overlong A
        badStorage(storage(1, "/x", 4));
        badStorage(storage(1, "/x", 65535));
        badStorage(storage(21, "/x", 0));
        badStorage(storage(0, "", 0));
        for (String path : new String[]{"relative", "/", "/x/", "/x/../y", "/./x", "/a//b",
                "/x\0y", "/\uD800", "/" + "x".repeat(4096)}) {
            badStorage(storage(1, path, 0));
            badWrite(1, path, 0);
        }
        badWrite(1, "/x", 65536);
        badWrite(21, "/x", 0);
        badWrite(20, "/" + "a".repeat(4095), 0);
        badStorage(storage(20, "/" + "a".repeat(4095), 0));
        badContacts(new byte[]{1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1});
        badContacts(contacts(0, 1,1,1));
        badContacts(contacts(-1, 1,1,1));
        badContacts(contacts(1, 0,0,0));
        badContacts(contacts(1, 4,1,1));
        badContacts(contacts(1, 1,Integer.MAX_VALUE,0));
        badContacts(contacts(1, 0,-1,0));
        badContacts(contacts(1, 1,1,1, 1,1,1));
        badContacts(contacts(1, 2,1,1, 1,1,1));
        badContacts(contacts(1, 0,50,50, 1,51,51));
        badContacts(contacts(1, 0,101,101, 1,1,1));
        byte[] duplicate = contacts(1, 0,2,2);
        duplicate[duplicate.length - 1] = 1;
        badContacts(duplicate);

        for (boolean legacy : new boolean[]{false, true}) {
            restored(legacy, s, c, s, c);
            restored(legacy, s, duplicate, s, null);
            restored(legacy, new byte[0], c, null, c);
            restored(legacy, new byte[0], duplicate, null, null);
            restored(legacy, null, null, null, null);
        }
        System.out.println(checks + " codec and restore assertions passed");
    }
}
