# Sourced by compile.sh. Compile RPC dispatch only, with inert dependencies.
rpc="$build/rpc"
python3 -I "$here/rpc.py" "$donor" "$rpc"
cat > "$rpc/App.java" <<'JAVA'
package app.grapheneos.gmscompat;
class App { static void maybeInit(android.content.Context context) {} }
JAVA
cat > "$rpc/Handles.kt" <<'KOTLIN'
package app.grapheneos.gmscompat
object BinderGms2Gca : android.os.Binder()
object BinderClientOfGmsCore2Gca : android.os.Binder()
KOTLIN
{ echo "package prompt.tests"; python3 -I "$here/pending.py" --tests; } > "$rpc/Tests.kt"
javac -proc:none -cp "$build/classes:$framework" -d "$rpc/classes" "$rpc"/*.java
JAVA_HOME="$orig/prebuilts/jdk/jdk21/linux-x86" "$orig/external/kotlinc/bin/kotlinc" \
    -jvm-target 17 -cp "$rpc/classes:$build/classes:$framework" -d "$rpc/out" "$rpc"/*.kt
test -s "$rpc/out/app/grapheneos/gmscompat/RpcProvider.class"
echo "Companion dispatch compiled with stand-in Binder objects and app initialization"
java -cp "$rpc/out:$orig/external/kotlinc/lib/kotlin-stdlib.jar" CallerKt
java -cp "$rpc/out:$orig/external/kotlinc/lib/kotlin-stdlib.jar" prompt.tests.TestsKt
