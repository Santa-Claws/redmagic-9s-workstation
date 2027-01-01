// JDK 17+. Only release the bytes whose JAR signature was verified under the repository pin.
import java.io.InputStream;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.Locale;
import java.util.jar.JarFile;

class SignedEntry {
    // F-Droid main repository signing certificate, see Release Channels and Signing Keys.
    private static final String PIN =
            "43238d512c1e5eb2d6569f4a3afbf5523418b82e0a3ed1552770abb9a9c9ccab";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("expected entry.jar");
        try (var file = new JarFile(args[0], true)) {
            var names = new HashSet<String>();
            var entries = file.entries();
            while (entries.hasMoreElements()) {
                String name = entries.nextElement().getName();
                if (!names.add(name.toUpperCase(Locale.ROOT)) ||
                        !name.matches("entry\\.json|META-INF/(MANIFEST\\.MF|[A-Z0-9_-]+\\.(SF|RSA))")) {
                    throw new SecurityException("unexpected or duplicate entry");
                }
            }
            var e = file.getJarEntry("entry.json");
            if (names.size() != 4 || e == null || e.getSize() <= 0 || e.getSize() > 131072) {
                throw new SecurityException("repo entry missing or oversized");
            }
            byte[] bytes;
            try (InputStream input = file.getInputStream(e)) {
                bytes = input.readNBytes(131073);
                if (bytes.length != e.getSize() || input.read() != -1) {
                    throw new SecurityException("inconsistent signed entry");
                }
            }
            var signers = e.getCodeSigners();
            if (signers == null || signers.length != 1) {
                throw new SecurityException("expected one signer of entry.json");
            }
            var certs = signers[0].getSignerCertPath().getCertificates();
            var digest = MessageDigest.getInstance("SHA-256");
            if (certs.size() != 1 ||
                    !PIN.equals(HexFormat.of().formatHex(digest.digest(certs.get(0).getEncoded())))) {
                throw new SecurityException("wrong repository signer");
            }
            System.out.write(bytes);
            System.out.flush();
        }
    }
}
