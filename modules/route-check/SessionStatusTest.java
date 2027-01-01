package org.redmagicworkstation.routecheck;

public final class SessionStatusTest {
    private static void check(boolean expected) {
        if (!expected) throw new AssertionError();
    }

    public static void main(String[] args) {
        for (boolean opted : new boolean[]{false, true}) {
            for (boolean resumed : new boolean[]{false, true}) {
                SessionStatus status = new SessionStatus(opted);
                check(status.report(false).equals("replies=0 done=false pip=false"));
                check(!status.enterOnFirstEcho(1, true));
                status.echo(1);
                check(status.enterOnFirstEcho(1, resumed) == (opted && resumed));
                check(!status.enterOnFirstEcho(1, true));
                for (int n = 2; n <= 45; n++) {
                    status.echo(n);
                    check(!status.enterOnFirstEcho(n, true));
                }
                status.finish();
                check(status.report(true).equals("replies=45 done=true pip=true"));
                check(status.finalLabel().equals("Ended\n45 / 45"));
            }
        }
        SessionStatus delayed = new SessionStatus(true);
        delayed.echo(1);
        delayed.finish();
        check(!delayed.enterOnFirstEcho(1, true));
        check(delayed.report(false).equals("replies=1 done=true pip=false"));
        check(delayed.finalLabel().equals("Ended\n1 / 45"));
        System.out.println("Session opt-in, first echo, delayed callback and counters passed");
    }
}
