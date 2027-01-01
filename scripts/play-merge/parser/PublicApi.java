import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.lang.constant.ClassDesc;
import java.lang.constant.MethodTypeDesc;
import java.lang.reflect.AccessFlag;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;

// Android class initializers and native methods cannot run here. Project only the public
// method names checked by checkStubDef, including inherited names, from the built classes.
// Method names NEVER come from the config. Run projection and reflection in separate JVMs.
class PublicApi {
    static void names(String type, Set<String> methods, boolean inheritedInterface) throws IOException {
        if (type.equals("java/lang/Object")) return;
        try (var input = ClassLoader.getSystemResourceAsStream(type + ".class")) {
            if (input == null) throw new IOException("Missing framework class " + type);
            ClassModel model = ClassFile.of().parse(input.readAllBytes());
            for (var method : model.methods()) {
                if (inheritedInterface && method.flags().has(AccessFlag.STATIC)) continue;
                String name = method.methodName().stringValue();
                if (method.flags().has(AccessFlag.PUBLIC) && !name.startsWith("<")) methods.add(name);
            }
            if (model.superclass().isPresent())
                names(model.superclass().get().asInternalName(), methods, false);
            for (var i : model.interfaces()) names(i.asInternalName(), methods, true);
        }
    }

    public static void main(String[] args) throws IOException {
        boolean active = false;
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            line = line.trim();
            if (line.startsWith("[[")) {
                active = line.equals("[[stubs]]") || line.equals("[[stubs_15+]]");
            } else if (active && line.startsWith("[")) {
                String type = line.substring(1, line.length() - 1);
                String internal = type.replace('.', '/');
                var methods = new HashSet<String>();
                names(internal, methods, false);
                byte[] surface = ClassFile.of().build(ClassDesc.of(type), c -> {
                    c.withFlags(ClassFile.ACC_PUBLIC | ClassFile.ACC_ABSTRACT);
                    for (String name : methods)
                        c.withMethod(name, MethodTypeDesc.ofDescriptor("()V"),
                            ClassFile.ACC_PUBLIC | ClassFile.ACC_ABSTRACT, m -> {});
                });
                Path path = Path.of("api", internal + ".class");
                Files.createDirectories(path.getParent());
                Files.write(path, surface);
            }
        }
    }
}
