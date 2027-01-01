#!/usr/bin/env bash
# Run inside the generated companion.* stage. Temporary fixture code stays outside src.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
kotlin=${1:?Pass the absolute path to external/kotlinc}
test -x "$kotlin/bin/kotlinc"
test -n "${JAVA_HOME:?Set JAVA_HOME to a JDK 21 installation}"
[[ ${PWD##*/} == companion.* ]]
mkdir settings-fixture
python3 -I -B - <<'PY'
from pathlib import Path
pkg = Path('src/app/grapheneos/gmscompat')
out = Path('settings-fixture')
settings = (pkg/'PrivSettings.kt').read_text()
(out/'PrivSettings.kt').write_text('\n'.join(line for line in settings.splitlines()
                                        if not line.startswith('import android.')))
src = (pkg/'BinderGms2Gca.kt').read_text()
role = (pkg/'Role.kt').read_text()
body = src[src.index('    private val settingsOwners'):src.index('    override fun getMediaProjectionNotification')]
(out/'Registry.kt').write_text('''package app.grapheneos.gmscompat
class Registry {
    var owner = ""
    val ctx = Unit
    fun requireRole(context: Unit, expected: String?): String {
        check(context == ctx && expected == null)
        return owner
    }
''' + body.replace('override fun', 'fun') + '}\n' + role[role.index('private val configName'):])
PY
"$kotlin/bin/kotlinc" -jvm-target 17 -d settings-fixture/out settings-fixture/*.kt "$here/Fixtures.kt"
"$JAVA_HOME/bin/java" -cp "settings-fixture/out:$kotlin/lib/kotlin-stdlib.jar" app.grapheneos.gmscompat.FixturesKt
