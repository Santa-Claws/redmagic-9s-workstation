// SPDX-License-Identifier: Apache-2.0
package app.grapheneos.gmscompat;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.TreeSet;

/** Host only. Obtain names accepted by the unchanged strict parser. */
final class Surface {
    public static void main(String[] args) throws Exception {
        var c = Candidate.parse(Files.readString(Path.of("179")), true);
        var names = new TreeSet<String>();
        c.stubs.forEach((type, methods) -> methods.keySet().forEach(m -> names.add(type + "#" + m)));
        c.spoofSelfPermissionChecksMap.values().forEach(names::addAll);
        names.forEach(System.out::println);
    }
}
