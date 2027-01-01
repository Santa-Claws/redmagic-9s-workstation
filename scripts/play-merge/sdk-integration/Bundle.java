// SPDX-License-Identifier: Apache-2.0
package android.os;

// Host-only value recorder.
public final class Bundle {
    private final java.util.Map<String, Integer> fields = new java.util.HashMap<>();
    public Bundle(int capacity) {}
    public void putInt(String k, int v) { fields.put(k, v); }
    public int getInt(String k, int fallback) { return fields.getOrDefault(k, fallback); }
    public int size() { return fields.size(); }
}
