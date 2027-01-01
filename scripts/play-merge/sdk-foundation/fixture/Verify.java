// SPDX-License-Identifier: Apache-2.0
package com.android.internal.gmscompat;

public final class Verify {
    private Verify() {}

    public static boolean measurement(long token) {
        return token == 0x696e7fd320000021L && Caps.decode(token).version == 179;
    }
}
