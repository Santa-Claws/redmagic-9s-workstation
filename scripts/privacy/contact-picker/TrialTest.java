package org.redmagicworkstation.contactpicker;

import static org.redmagicworkstation.contactpicker.Trial.*;

public final class TrialTest {
    private static int cases;
    private static void check(boolean ok) {
        if (!ok) throw new AssertionError("case " + cases);
        cases++;
    }

    private static final class Fake implements Trial.Access {
        long time = 1000, expires = 1200, delay;
        int row, mode = READ, other;
        Result chosen = Result.MATCH, denied = Result.DENIED;
        boolean limited = true, frozen;
        public boolean limited() { return limited; }
        public int grants(int i) { return i == row ? (time < expires ? mode : NONE) : other; }
        public Result probe(int i) {
            time += delay;
            return i == row && time < expires ? chosen : denied;
        }
        public long now() { return time; }
        public void pause() { if (!frozen) time += 50; }
    }

    public static void main(String[] args) {
        String h = "ranchu", p = "sdk_phone64_x86_64", t = "userdebug", a = "x86_64";
        check(eligible(36, h, p, t, a, true));
        check(!eligible(35, h, p, t, a, true));
        check(!eligible(36, "other", p, t, a, true));
        check(!eligible(36, h, "other", t, a, true));
        check(!eligible(36, h, p, "user", a, true));
        check(!eligible(36, h, p, t, "arm64-v8a", true));
        check(!eligible(36, h, p, t, a, false));
        for (int i = 0; i <= 1; i++) {
            Fake f = new Fake();
            f.row = i;
            check(!baseline(f));
            check(selected(f, i));
            check(!selected(f, 1-i));
            check(expiry(f, i, 1000) == 200);
            check(baseline(f));
            check(expiry(f, i, 1200) == 0);
            f.time = 1000;
            for (int mode : new int[]{NONE, WRITE, READ | WRITE}) {
                f.mode = mode;
                check(!selected(f, i));
                check(expiry(f, i, 1000) < 0);
            }
            f.mode = READ;
            for (int mode : new int[]{READ, WRITE, READ | WRITE}) {
                f.other = mode;
                check(!selected(f, i));
                check(expiry(f, i, 1000) < 0);
            }
            f.other = NONE;
            f.limited = false;
            check(!selected(f, i));
            check(expiry(f, i, 1000) < 0);
            f.limited = true;
            for (Result r : new Result[]{Result.DENIED, Result.OTHER}) {
                f.chosen = r;
                check(!selected(f, i));
            }
            f.chosen = Result.MATCH;
            for (Result r : new Result[]{Result.MATCH, Result.OTHER}) {
                f.denied = r;
                check(!selected(f, i));
                check(expiry(f, i, 1000) < 0);
                f.time = 1000;
            }
            f.denied = Result.DENIED;
            check(expiry(f, i, -1) < 0);
            check(expiry(f, i, 1001) < 0);
            f.frozen = true;
            check(expiry(f, i, 1000) < 0);
            f.frozen = false;
            f.expires = 6000;
            check(expiry(f, i, 1000) < 0);
            f.delay = 2600;
            check(expiry(f, i, 6000) < 0);
        }
        System.out.println(cases + " environment, marker access and expiry checks passed");
    }
}
