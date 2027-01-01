// Offline inspection with the ASM bundled in the pinned lockedregioncodeinjection tool.
import java.io.IOException;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;

final class LockCalls {
    record Site(String owner, String method, String desc, String hook) {}

    static void count(Map<Site, Integer> sites, List<String> hooks, String file, int delta)
            throws IOException {
        try (var jar = new ZipFile(file)) {
            for (var entry : jar.stream().filter(e -> e.getName().endsWith(".class")).toList()) {
                try (var in = jar.getInputStream(entry)) {
                    var cls = new ClassReader(in);
                    cls.accept(new ClassVisitor(Opcodes.ASM9) {
                        @Override public MethodVisitor visitMethod(int access, String name,
                                String desc, String signature, String[] exceptions) {
                            return new MethodVisitor(Opcodes.ASM9) {
                                @Override public void visitMethodInsn(int op, String target,
                                        String called, String type, boolean iface) {
                                    if (op != Opcodes.INVOKESTATIC) return;
                                    String hook = target + "." + called;
                                    if (!hooks.contains(hook)) return;
                                    var site = new Site(cls.getClassName(), name, desc, hook);
                                    sites.merge(site, delta, Integer::sum);
                                }
                            };
                        }
                    }, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
                }
            }
        }
    }

    static Map<Site, Integer> delta(List<String> hooks, String before, String after)
            throws IOException {
        Map<Site, Integer> result = new HashMap<>();
        count(result, hooks, before, -1);
        count(result, hooks, after, 1);
        result.values().removeIf(v -> v == 0);
        if (result.values().stream().anyMatch(v -> v < 0)) throw new AssertionError("hook loss");
        return result;
    }

    public static void main(String[] args) throws IOException {
        var hooks = List.of((args[0] + "," + args[1]).split(","));
        var stock = delta(hooks, args[2], args[3]);
        var candidate = delta(hooks, args[4], args[5]);
        if (hooks.size() != 8) throw new AssertionError("unexpected targets");
        // AppsFilterImpl renamed the method. The lock sites must move with it.
        String pm = "com/android/server/pm/";
        for (int i : List.of(3, 7)) {
            String hook = hooks.get(i);
            var old = new Site(pm + "AppsFilterImpl", "grantImplicitAccess", "(IIZ)Z", hook);
            var moved = new Site(old.owner(), "grantImplicitAccess2", old.desc(), hook);
            int expected = (i == 3 ? 2 : 4);
            if (stock.remove(old) != expected || stock.put(moved, expected) != null) {
                throw new AssertionError("filter");
            }
        }
        // Check every new site independently, including reset calls on early exits.
        String gps = "Landroid/content/pm/GosPackageState;";
        for (int i : List.of(1, 5)) {
            var site = new Site("com/android/server/am/ActivityManagerService$LocalService",
                    "onGosPackageStateChanged", "(I" + gps + ")V", hooks.get(i));
            if (stock.put(site, i == 1 ? 1 : 2) != null) throw new AssertionError("AM hook");
        }
        for (int i : List.of(3, 7)) {
            var site = new Site(pm + "GosPackageStatePmHooks", "set",
                    "(L" + pm + "PackageManagerService;IILjava/lang/String;I" + gps + "I)Z",
                    hooks.get(i));
            if (stock.put(site, i == 3 ? 1 : 8) != null) throw new AssertionError("PM hook");
        }
        if (!stock.equals(candidate)) throw new AssertionError("hook drift");
        for (String hook : hooks) {
            int total = candidate.entrySet().stream().filter(e -> e.getKey().hook().equals(hook))
                    .mapToInt(Map.Entry::getValue).sum();
            if (total == 0) throw new AssertionError("missing hook");
            System.out.println(hook + " +" + total);
        }
    }
}
