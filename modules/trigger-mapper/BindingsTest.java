package org.redmagicworkstation.triggermapper;

public final class BindingsTest {
    public static void main(String[] args) {
        Bindings b = new Bindings();
        assert !b.release(0);
        assert b.down(0, 0, () -> true);
        assert b.down(0, 1, () -> { throw new AssertionError("repeated"); });
        assert !b.down(1, 0, () -> false);
        assert !b.down(1, 1, () -> true);
        assert b.release(0);
        assert !b.release(1);
        assert !b.release(0);
        assert b.down(1, 0, () -> true);
        assert b.down(0, 0, () -> true);
        assert b.release(1) && b.release(0);
    }
}
