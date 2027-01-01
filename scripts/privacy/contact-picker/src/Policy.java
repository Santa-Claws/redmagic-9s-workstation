package org.redmagicworkstation.contactpicker;

import android.content.Intent;

final class Policy {
    private static final String PREFIX = "content://com.android.contacts/data/";
    private static final int GRANTS = Intent.FLAG_GRANT_READ_URI_PERMISSION
            | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION
            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION;

    static boolean accepts(String uri, int flags, boolean clip) {
        if (clip || (flags & GRANTS) != Intent.FLAG_GRANT_READ_URI_PERMISSION
                || uri == null || !uri.startsWith(PREFIX)
                || uri.length() > PREFIX.length() + 19) return false;
        String id = uri.substring(PREFIX.length());
        if (!id.matches("[1-9][0-9]{0,18}")) return false;
        return id.length() < 19 || id.compareTo("9223372036854775807") <= 0;
    }
}
