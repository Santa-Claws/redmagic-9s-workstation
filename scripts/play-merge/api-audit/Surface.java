// Parse only. Do not load Android classes, resolve symbols or run annotation processors.
import com.sun.source.tree.*;
import com.sun.source.util.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import javax.lang.model.element.Modifier;
import javax.tools.*;

class Surface {
    static String surface(TreePath path, ModifiersTree mods, String parent, boolean implicit) {
        Set<Modifier> flags = mods.getFlags();
        if (flags.contains(Modifier.PRIVATE) || !(implicit || flags.contains(Modifier.PUBLIC)
                || flags.contains(Modifier.PROTECTED))) return "-";
        String doc = trees.getDocComment(path);
        for (AnnotationTree a : mods.getAnnotations()) {
            if (a.getAnnotationType().toString().matches("(android.annotation.)?SystemApi")) {
                if (a.toString().contains("MODULE_LIBRARIES")) return "module-lib";
                if (a.toString().contains("SYSTEM_SERVER")) return "-";
                return "system";
            }
        }
        if (doc != null && (doc.contains("@hide") || doc.contains("@removed"))) return "-";
        return parent;
    }

    static Trees trees;

    static void visit(TreePath path, String pkg, String parent, boolean implicit) {
        if (!(path.getLeaf() instanceof ClassTree type)) return;
        String name = pkg + "." + type.getSimpleName();
        String owner = surface(path, type.getModifiers(), parent, implicit);
        if (owner.equals("-")) return;
        System.out.println(owner + " " + name);
        boolean iface = type.getKind() == Tree.Kind.INTERFACE;
        for (Tree member : type.getMembers()) {
            TreePath next = new TreePath(path, member);
            String exposure, symbol;
            if (member instanceof MethodTree m) {
                exposure = surface(next, m.getModifiers(), owner, iface);
                symbol = m.getName() + "(" + m.getParameters().stream()
                        .map(v -> v.getType().toString()).collect(Collectors.joining(",")) + ")"
                        + (m.getReturnType() == null ? "" : ":" + m.getReturnType());
            } else if (member instanceof VariableTree v) {
                exposure = surface(next, v.getModifiers(), owner, iface);
                symbol = v.getName() + ":" + v.getType();
            } else {
                visit(next, name, owner, iface);
                continue;
            }
            if (!exposure.equals("-")) System.out.println(exposure + " " + name + "#" + symbol);
        }
    }

    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var fm = compiler.getStandardFileManager(diagnostics, null, null)) {
            var task = (JavacTask) compiler.getTask(null, fm, diagnostics,
                    List.of("-proc:none"), null, fm.getJavaFileObjects(args));
            trees = Trees.instance(task);
            for (CompilationUnitTree unit : task.parse()) {
                var root = new TreePath(unit);
                for (Tree stmt : unit.getTypeDecls()) {
                    visit(new TreePath(root, stmt), unit.getPackageName().toString(), "public", false);
                }
            }
            for (var d : diagnostics.getDiagnostics()) {
                if (d.getKind() == Diagnostic.Kind.ERROR) throw new IllegalStateException(d.toString());
            }
        }
    }
}
