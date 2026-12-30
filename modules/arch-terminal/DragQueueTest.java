package org.redmagicworkstation.archterminal;

public final class DragQueueTest {
    public static void main(String[] args) {
        DragQueue q=new DragQueue();
        assert !q.offer(DragQueue.MOVE,10,10);
        assert !q.offer(DragQueue.DOWN,480,0);
        assert q.offer(DragQueue.DOWN,0,0);
        assert !q.offer(DragQueue.DOWN,5,5);
        assert q.poll()==0x40000000;
        for(int i=1;i<=479;i++)assert q.offer(DragQueue.MOVE,i,50);
        assert q.poll()==(0x80000000 | 479<<16 | 50);
        assert q.poll()==null;
        assert q.offer(DragQueue.MOVE,120,75);
        assert q.offer(DragQueue.UP,300,287);
        assert q.offer(DragQueue.DOWN,3,4);
        assert q.offer(DragQueue.UP,3,4);
        assert q.poll()==(0xc0000000 | 300<<16 | 287);
        assert q.poll()==0x40030004;
        assert q.poll()==0xc0030004;
        assert q.poll()==null;
        for(int i=0;i<50;i++)if(q.offer(DragQueue.DOWN,0,0))assert q.offer(DragQueue.UP,0,0);
        int edges=0;
        while(q.poll()!=null)edges++;
        assert edges>0 && edges<=16 && edges%2==0;
    }
}
