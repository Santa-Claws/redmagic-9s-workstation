package org.redmagicworkstation.archterminal;

public final class PlainOutputTest {
    public static void main(String[] args) {
        String raw = "\033[?25lbash 5.3\r\n\033[?25h\033]0;title\007tiro:\033[32m~\033[0m $ ";
        for (int i=0; i<=raw.length(); i++) {
            PlainOutput p = new PlainOutput();
            assert (p.filter(raw.substring(0,i)) + p.filter(raw.substring(i))).equals("bash 5.3\ntiro:~ $ ");
        }
        PlainOutput p = new PlainOutput();
        assert p.filter("hello\033]0;a\033").equals("hello");
        assert p.filter("\\world").equals("world");
    }
}
