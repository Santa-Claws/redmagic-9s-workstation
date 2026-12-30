package org.redmagicworkstation.archterminal;

import java.util.ArrayDeque;

/** UI thread only. Keep button edges and replace unsent motion with the latest position. */
final class DragQueue {
    static final int DOWN=1, MOVE=2, UP=3;
    private final ArrayDeque<Integer> pending=new ArrayDeque<>();
    private boolean pressed;
    private int last;

    boolean offer(int action,int x,int y) {
        if(x<0 || x>=480 || y<0 || y>=288) return false;
        int point=(x<<16)|y;
        if(action==DOWN) {
            if(pressed || pending.size()>13)return false; // Reserve space for motion and release.
            pressed=true;
        } else {
            if(!pressed || (action!=MOVE && action!=UP))return false;
            if(action==MOVE && point==last)return false;
            if(!pending.isEmpty() && (pending.getLast()>>>30)==MOVE)pending.removeLast();
            if(action==UP)pressed=false;
        }
        last=point;
        pending.addLast((action<<30)|point);
        return true;
    }

    Integer poll() {return pending.pollFirst();}
}
