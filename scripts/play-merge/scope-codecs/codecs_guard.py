"""Pure transform for the internal disabled overlay. No product or device I/O."""
from hashlib import sha256

ANDROID = "frameworks/base/core/java/android/"
SERVER = "frameworks/base/services/core/java/com/android/server/pm/GosPackageState"
STORAGE = ANDROID + "app/StorageScope.java"
CONTACTS = ANDROID + "ext/cscopes/ContactScopesStorage.java"
XML = SERVER + "Persistence.java"
PM = SERVER + "PmHooks.java"

PINS = {
    STORAGE: "cc03eefdd34eb8679937e5a00fc353134787633d914e38257ae999360593c634",
    CONTACTS: "8b8e5e372d22a9f74ea07bb4f86e947902308b051de5169188c7b01fc729f5f2",
    XML: "09772e91ebe2ef11d44d16acb7f1a3f23fd275a8816a24a1b2243ee2fd3474f7",
    PM: "0d2a904e4fdd1e174937199fb24929133b4e072afcd4bcabca139322f64e897c",
}


def replace(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Unexpected source at {old!r}")
    return text.replace(old, new)


def storage(src):
    src = replace(src, "    private static final int VERSION = 0;", r"""    private static final int VERSION = 0;

    private static boolean validEntry(String path, int flags) {
        if ((flags & ~(FLAG_ALLOW_WRITES | FLAG_IS_DIR)) != 0 ||
                path.length() > 4096 || !path.startsWith("/") || path.endsWith("/") ||
                path.indexOf('\0') >= 0 || !java.nio.charset.StandardCharsets.UTF_8.newEncoder().canEncode(path)
                || path.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 4096) {
            return false;
        }
        for (String part : path.substring(1).split("/", -1)) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")) return false;
        }
        return true;
    }""")
    src = replace(src, "                s.writeUTF(scope.path);", """                if (!validEntry(scope.path, scope.flags)) throw new IllegalArgumentException();
                s.writeUTF(scope.path);""")
    src = replace(src, "            return bos.toByteArray();", """            // BinaryXmlSerializer.attributeBytesHex uses an unsigned short.
            if (bos.size() > 65535) throw new IllegalArgumentException();
            return bos.toByteArray();""")
    src = replace(src, "if (ser == null)", "if (ser == null || ser.length > 65535)")
    src = replace(src, "            int cnt = s.readByte();", """            int cnt = s.readUnsignedByte();
            if (cnt == 0 || cnt > maxArrayLength()) return new StorageScope[0];""")
    src = replace(src, "                String path = s.readUTF();", """                // Reject impossible modified UTF-8 lengths before readUTF allocates.
                s.mark(2);
                int size = s.readUnsignedShort();
                if (size > 6144 || size + 2 > s.available()) return new StorageScope[0];
                s.reset();
                String path = s.readUTF();""")
    src = replace(src, "                arr[i] = new StorageScope(path, pathFlags);",
                  """                if (!validEntry(path, pathFlags)) return new StorageScope[0];
                arr[i] = new StorageScope(path, pathFlags);""")
    src = replace(src, "            return arr;", """            // Reject non-canonical modified UTF-8 and trailing bytes.
            if (s.available() != 0 || !java.util.Arrays.equals(ser, serializeArray(arr))) {
                return new StorageScope[0];
            }
            return arr;""")
    src = replace(src, '                Log.e(TAG, "unexpected version " + version);\n', '')
    src = replace(src, 'import android.util.Log;\n', '')
    src = replace(src, '    private static final String TAG = "StorageScope";\n', '')
    return replace(src, '            Log.e(TAG, "deserialization failed", e);\n', '')


def contacts(src):
    src = replace(src, 'import android.util.Log;\n', '')
    src = replace(src, '    private static final String TAG = "ContactScope";\n', '')
    src = replace(src, "if (getCount() >= MAX_COUNT_PER_PACKAGE)", """if (type < ContactScope.TYPE_GROUP || type >= ContactScope.TYPE_COUNT ||
                id <= 0 || getCount() >= MAX_COUNT_PER_PACKAGE)""")
    src = replace(src, "return gosPackageState.contactScopes == null;",
                  "return deserialize(gosPackageState).getCount() == 0;")
    start = src.index("        if (ser == null)")
    end = src.index("\n    }", start)
    return src[:start] + """        if (ser == null || ser.length > 1 + 5 * ContactScope.TYPE_COUNT
                + Long.BYTES * MAX_COUNT_PER_PACKAGE) return new ContactScopesStorage();
        var s = new DataInputStream(new ByteArrayInputStream(ser));
        try {
            if (s.readUnsignedByte() != VERSION) return new ContactScopesStorage();
            var result = new ContactScopesStorage();
            int previous = ContactScope.TYPE_GROUP - 1;
            do {
                int type = s.readUnsignedByte();
                int count = s.readInt();
                if (type <= previous || type >= ContactScope.TYPE_COUNT ||
                        count <= 0 || count > MAX_COUNT_PER_PACKAGE - result.getCount() ||
                        count > s.available() / Long.BYTES) return new ContactScopesStorage();
                previous = type;
                for (int i = 0; i < count; ++i) {
                    if (!result.add(type, s.readLong())) return new ContactScopesStorage();
                }
            } while (s.available() != 0);
            return result;
        } catch (IOException e) {
            return new ContactScopesStorage();
        }""" + src[end:]


def persistence(src):
    src = replace(src, "    /** @see Settings#writePackageRestrictions */", """    // Preserve the enable flags, drop only malformed selections on restore.
    static GosPackageState validated(GosPackageState ps) {
        byte[] storage = ps.storageScopes;
        byte[] contacts = ps.contactScopes;
        if (storage != null && android.app.StorageScope.deserializeArray(ps).length == 0) {
            storage = null;
        }
        if (contacts != null && android.ext.cscopes.ContactScopesStorage.isEmpty(ps)) {
            contacts = null;
        }
        if (storage == ps.storageScopes && contacts == ps.contactScopes) return ps;
        return new GosPackageState(ps.flagStorage1, ps.packageFlagStorage, storage, contacts);
    }

    /** @see Settings#writePackageRestrictions */""")
    for attr, field in (("STORAGE", "storage"), ("CONTACT", "contact")):
        src = replace(src, f"{field}Scopes = parser.getAttributeBytesHex(i);",
                      f"{field}Scopes = parser.getAttributeBytesHex(null, ATTR_{attr}_SCOPES, null);")
    return replace(src, "return new GosPackageState(flagStorage1, packageFlagStorage, storageScopes, contactScopes);",
                   """return validated(new GosPackageState(flagStorage1, packageFlagStorage,
                storageScopes, contactScopes));""", 2)


def pm(src):
    line = "            packageSetting.setGosPackageState(userId, updatedGosPs);"
    return replace(src, line, """            // Only validate fields that survived caller and shared-UID checks.
            if (GosPackageStatePersistence.validated(updatedGosPs) != updatedGosPs) {
                return false;
            }
""" + line)


def transform(before):
    result = before.copy()
    for path, apply in ((STORAGE, storage), (CONTACTS, contacts), (XML, persistence), (PM, pm)):
        if sha256(before[path]).hexdigest() != PINS[path]:
            raise ValueError("Unreviewed scope input " + path)
        result[path] = apply(before[path].decode()).encode()
    return result
