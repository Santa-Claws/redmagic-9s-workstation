package com.android.internal.gmscompat;

// One token per exact emulated key. No URI, key, value or operation on the wire.
// The authenticated owner's UID lets the private receiver reject a forwarded token.
oneway interface IEmulatedSettingObserver {
    void changed(int ownerUid);
}
