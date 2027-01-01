import android.content.pm.ApplicationInfo;
import android.os.Parcel;
public class Smoke {
  public static void main(String[] args) throws Exception {
    System.out.println("ART-SMOKE DEX " + System.getProperty("java.vm.name") + " "
        + System.getProperty("os.arch"));
    if (Smoke.class.getClassLoader() == null)
      throw new AssertionError();
    if (args.length >= 3)
      parcel();
    for (String c : args) {
      Class<?> x = Class.forName(c, false, null);
      if (x.getClassLoader() != null && x.getClassLoader() == Smoke.class.getClassLoader())
        throw new AssertionError();
      System.out.println("ART-SMOKE type " + x.getName());
    }
    if (args.length == 4) {
      Class<?> probe = Class.forName("android.app.StartupProbe", false, null);
      if (probe.getClassLoader() != ApplicationInfo.class.getClassLoader())
        throw new AssertionError();
      probe.getMethod("main", String[].class).invoke(null, (Object) new String[0]);
      System.out.println("ART-SMOKE receipt returned");
    }
  }

  static void parcel() {
    if (android.os.Process.myUid() != 10000 || android.os.Build.VERSION.SDK_INT != 36)
      throw new AssertionError();
    for (int flag : new int[] {ApplicationInfo.FLAG_STOPPED, 0}) {
      ApplicationInfo a = new ApplicationInfo();
      a.uid = 10000;
      a.packageName = "test.fixture";
      a.processName = "test.fixture:sample";
      a.flags = flag;
      a.targetSdkVersion = 36;
      Parcel p = Parcel.obtain();
      try {
        a.writeToParcel(p, 0);
        p.setDataPosition(0);
        ApplicationInfo b = ApplicationInfo.CREATOR.createFromParcel(p);
        if (a == b || b.uid != a.uid || b.flags != flag || b.targetSdkVersion != 36
            || !a.packageName.equals(b.packageName) || !a.processName.equals(b.processName)
            || p.dataAvail() != 0)
          throw new AssertionError();
      } finally {
        p.recycle();
      }
    }
    System.out.println("ART-SMOKE PARCEL OK uid=10000 sdk=36 stopped=both");
  }
}
