package org.redmagicworkstation.pickervm;

import android.content.*;
import android.os.SystemClock;

/** Kept below the production sender. Process death loses the session. */
public final class Arm extends Gate {
    static final class Session {
        final long[] ids;
        final long deadline;
        boolean consumed, verified;

        Session(Intent arm, long now) {
            need(arm.getData() == null && arm.getSelector() == null && arm.getClipData() == null
                    && (arm.getFlags() & MASK) == 0);
            ids = new long[]{arm.getLongExtra("rgb", -1), arm.getLongExtra("minus", -1)};
            need(ids[0] > 0 && ids[1] > 0 && ids[0] != ids[1]);
            deadline = now + LIMIT;
        }

        void consume(long now) {
            need(!consumed && now < deadline);
            consumed = true;
        }
    }

    static Session active;
    private Session mine;

    @Override void begin() throws Exception {
        need(active == null && DONOR.equals(getCallingPackage())
                && DONOR.equals(getInitialCaller().getPackage()) && donorUid == getInitialCaller().getUid());
        mine = new Session(getIntent(), SystemClock.elapsedRealtime());
        Receive.probe(this, mine);
        show("ARMED", "Open Tiro Pixel Share. Pick RGB, never the orange minus.", () -> {
            need(active == null);
            active = mine;
            startActivityForResult(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                    .setClassName(SENDER, SENDER + ".ShareActivity"), 1);
        });
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        try {
            check();
            need(request == 1 && result == RESULT_CANCELED && data == null && mine == active
                    && mine.verified && SystemClock.elapsedRealtime() < mine.deadline);
            Receive.probe(this, mine);
            setResult(RESULT_OK);
        } catch (Exception e) {
            setResult(RESULT_CANCELED);
        }
        finish();
    }

    @Override void fail() {
        setResult(RESULT_CANCELED);
        finish();
    }

    @Override protected void onDestroy() {
        if (active == mine) active = null;
        super.onDestroy();
    }
}
