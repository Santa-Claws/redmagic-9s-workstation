package org.redmagicworkstation.triggermapper;

public final class BindingsTest {
    public static void main(String[] args) {
        // Portrait overlay was 93 px below the physical display origin.
        int y = 2290;
        for (int i = 0; i < 10; i++) {
            int local = TargetPosition.local(y, 93, 2387, 178);
            assert local == 2108;
            y = 93 + local + 89;
        }
        assert y == 2290;
        assert TargetPosition.local(558, 0, 1116, 178) == 469;
        assert TargetPosition.local(0, 93, 2387, 178) == 0;
        assert TargetPosition.local(2480, 93, 2387, 178) == 2209;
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
