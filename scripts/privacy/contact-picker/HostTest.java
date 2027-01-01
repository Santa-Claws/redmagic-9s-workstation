package org.redmagicworkstation.contactpicker;

public final class HostTest {
    private static int checks;

    private static void check(String uri, int flags, boolean clip, boolean expected) {
        if (Policy.accepts(uri, flags, clip) != expected) throw new AssertionError("case " + checks);
        checks++;
    }

    public static void main(String[] args) {
        String root = "content://com.android.contacts/data/";
        check(root + "1", 1, false, true);
        check(root + Long.MAX_VALUE, 1, false, true);
        check(null, 1, false, false);
        for (String suffix : new String[]{"", "0", "-1", "+1", "01", "%31", "1/", "2#x",
                "2?directory=0", "1/2", "1\n", "9223372036854775808", "11111111111111111111"}) {
            check(root + suffix, 1, false, false);
        }
        for (String other : new String[]{"content://com.android.contacts/contacts/1",
                "content://0@com.android.contacts/data/1", "content://com.android.contacts.evil/data/1",
                "file:///data/1", "content://contacts/data/1"}) {
            check(other, 1, false, false);
        }
        for (int flags : new int[]{0, 2, 3, 65, 129, 195}) check(root + "1", flags, false, false);
        check(root + "1", 1, true, false);
        System.out.println(checks + " URI and grant policy checks passed");
    }
}
