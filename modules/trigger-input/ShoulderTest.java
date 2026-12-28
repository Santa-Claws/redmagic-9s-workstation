package org.redmagicworkstation.input;

public final class ShoulderTest {
    public static void main(String[] args) {
        String group = "goodix_fp";
        assert Shoulder.identify(group, false, false, 65, 7) == 0;
        assert Shoulder.identify(group, false, false, 66, 8) == 1;
        assert Shoulder.identify("nubia_tgk_aw_sar0_ch0", false, false, 65, 7) == 0;
        assert Shoulder.identify("nubia_tgk_aw_sar1_ch0", false, false, 66, 8) == 1;
        assert Shoulder.identify("nubia_tgk_aw_sar0_ch0", false, false, 66, 8) == -1;
        assert Shoulder.identify(group, true, false, 65, 7) == -1;
        assert Shoulder.identify(group, false, true, 65, 7) == -1;
        assert Shoulder.identify(group, false, false, 66, 7) == -1;
        assert Shoulder.identify(group, false, false, 65, 1) == -1;
        assert Shoulder.identify(null, false, false, 66, 8) == -1;
        assert Shoulder.identify("keyboard", false, false, 65, 7) == -1;
    }
}
