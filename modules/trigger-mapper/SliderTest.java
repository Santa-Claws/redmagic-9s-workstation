package org.redmagicworkstation.triggermapper;

public final class SliderTest {
    public static void main(String[] args) {
        String name = "gpio-keys_nubia";
        assert Slider.direction(name, false, false, 398, true, false) == 1;
        assert Slider.direction(name, false, false, 399, false, true) == 0;
        assert Slider.direction(name, true, false, 398, true, false) == -1;
        assert Slider.direction(name, false, true, 398, true, false) == -1;
        assert Slider.direction(name, false, false, 398, false, true) == -1;
        assert Slider.direction("other", false, false, 399, false, true) == -1;
    }
}
