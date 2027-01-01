package fixture.access;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;
import org.robolectric.annotation.LooperMode;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 36, manifest = Config.NONE)
@LooperMode(LooperMode.Mode.PAUSED)
@GraphicsMode(GraphicsMode.Mode.LEGACY)
public class GenerationTest {
    @Test public void copy() { CasesKt.copy(); }
    @Test public void binding() { CasesKt.binding(); }
    @Test public void transitions() { CasesKt.transitions(); }
    @Test public void removals() { CasesKt.removals(); }
    @Test public void batch() { CasesKt.batch(); }
    @Test public void failure() { CasesKt.failure(); }
    @Test public void publication() { CasesKt.publication(); }
}
