package org.redmagicworkstation.triggermapper;

public final class BindingsTest {
    public static void main(String[] args) {
        Bindings b = new Bindings();
        assert Bindings.sensor("nubia_tgk_aw_sar0_ch0", 7) == 0;
        assert Bindings.sensor("nubia_tgk_aw_sar1_ch0", 8) == 1;
        assert Bindings.sensor("nubia_tgk_aw_sar0_ch0", 8) == -1;
        assert Bindings.sensor("keyboard", 7) == -1;
        assert Bindings.sensor(null, 8) == -1;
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
