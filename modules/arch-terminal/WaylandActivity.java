package org.redmagicworkstation.archterminal;

import android.app.Activity;
import android.graphics.*;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** One fixed Arch client, one frame in flight. No socket exposed to other apps. */
public final class WaylandActivity extends Activity {
    private static final int W=480,H=288, MINT=0xff64efd0;
    private final ExecutorService writer=Executors.newSingleThreadExecutor();
    private volatile Process process;
    private volatile boolean closed;
    private final DragQueue gestures=new DragQueue();
    private final Matrix inverse=new Matrix();
    private final float[] point=new float[2];
    private int active=-1, lastX, lastY;
    private boolean awaiting=true, ready;
    private Bitmap bitmap;
    private TextView status;
    private ImageView view;
    private volatile int frames;
    private boolean gpu;

    private TextView label(String title,int size,int color) {
        TextView t=new TextView(this);
        t.setText(title);
        t.setTextSize(size);
        t.setTypeface(Typeface.MONOSPACE);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER);
        return t;
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        gpu=Options.SCENE && getIntent().getBooleanExtra("gpu",false);
        LinearLayout layout=new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(0xff0c141e);
        int pad=(int)(16*getResources().getDisplayMetrics().density);
        layout.setOnApplyWindowInsetsListener((v,w)->{
            Insets i=w.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(i.left+pad,i.top+pad,i.right+pad,i.bottom+pad);
            return w;
        });
        layout.addView(label("TIRO   /   WAYLAND",18,MINT));
        layout.addView(label(gpu?"Tap or drag the sun":"Tap or drag the target",15,0xffdef0fa));
        view=new ImageView(this);
        view.setContentDescription(gpu?"Wayland sunset":"Wayland touch grid");
        view.setScaleType(ImageView.ScaleType.FIT_CENTER);
        view.setOnTouchListener((v,e)->touch(e));
        layout.addView(view,new LinearLayout.LayoutParams(-1,0,1));
        status=label("Starting offline Arch trial…",14,MINT);
        layout.addView(status);
        Button end=new Button(this);
        end.setText("End session");
        end.setAllCaps(false);
        end.setOnClickListener(v->finish());
        layout.addView(end);
        setContentView(layout);
        new Thread(this::session,"wayland-display").start();
    }

    private boolean touch(MotionEvent event){
        if(!ready || closed)return true;
        int action=event.getActionMasked();
        if(action==MotionEvent.ACTION_CANCEL){
            release();
            return true;
        }
        boolean down=action==MotionEvent.ACTION_DOWN;
        if(down && active!=-1)release();
        int index=down?0:event.findPointerIndex(active);
        if(index<0 || (!down && action!=MotionEvent.ACTION_MOVE &&
                action!=MotionEvent.ACTION_UP && action!=MotionEvent.ACTION_POINTER_UP))return true;
        if(action==MotionEvent.ACTION_POINTER_UP && event.getActionIndex()!=index)return true;
        if(!view.getImageMatrix().invert(inverse)){
            release();
            return true;
        }
        point[0]=event.getX(index);
        point[1]=event.getY(index);
        inverse.mapPoints(point);
        if(down && (point[0]<0 || point[1]<0 || point[0]>=W || point[1]>=H))return true;
        lastX=Math.max(0,Math.min(W-1,(int)point[0]));
        lastY=Math.max(0,Math.min(H-1,(int)point[1]));
        if(down){
            if(gestures.offer(DragQueue.DOWN,lastX,lastY))active=event.getPointerId(0);
        } else if(action==MotionEvent.ACTION_MOVE){
            gestures.offer(DragQueue.MOVE,lastX,lastY);
        } else {
            release();
        }
        pump();
        return true;
    }

    private void release(){
        if(active==-1)return;
        active=-1;
        gestures.offer(DragQueue.UP,lastX,lastY);
        pump();
    }

    // Each input produces exactly one frame. Wait for it before requesting the next.
    private void pump(){
        if(awaiting || closed)return;
        Integer event=gestures.poll();
        if(event==null)return;
        awaiting=true;
        writer.execute(()->{
            Process p=process;
            if(p==null || closed)return;
            try {
                DataOutputStream out=new DataOutputStream(p.getOutputStream());
                out.writeInt(event);
                out.flush();
            } catch(IOException ex) {p.destroy();}
        });
    }

    private void session(){
        Process p=null;
        String result="Session ended";
        try {
            String path=getApplicationInfo().nativeLibraryDir+"/libtiro.so";
            if(!Options.WAYLAND || !path.matches("/data/app/[a-zA-Z0-9_./~=+-]+/lib/arm64/libtiro[.]so")
                    || !new File(path).canExecute())throw new IOException("Launcher unavailable");
            ProcessBuilder pb=new ProcessBuilder("/product/bin/su","-c","exec "+path+(gpu?" wayland-gpu":" wayland"));
            pb.environment().clear();
            pb.environment().put("PATH","/system/bin:/product/bin");
            pb.redirectErrorStream(false);
            if(closed)return;
            p=pb.start();
            process=p;
            InputStream errors=p.getErrorStream();
            new Thread(()->{
                try {byte[] discard=new byte[512];while(errors.read(discard)>=0){}}catch(IOException ignored){}
            },"wayland-stderr").start();
            if(closed)return;
            DataInputStream in=new DataInputStream(new BufferedInputStream(p.getInputStream()));
            byte[] bytes=new byte[W*H*4];
            int[] colors=new int[W*H];
            while(!closed){
                int header=in.readInt();
                if(header!=0x574c3031){
                    byte[] extra=new byte[156];
                    int n=in.read(extra);
                    String error=new String(ByteBuffer.allocate(4).putInt(header).array())
                        +new String(extra,0,Math.max(n,0));
                    throw new IOException(error.replaceAll("[^ -~]"," "));
                }
                in.readFully(bytes);
                ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asIntBuffer().get(colors);
                runOnUiThread(()->{
                    if(closed)return;
                    // Reuse one bitmap. The worker cannot receive another frame until pump().
                    if(bitmap==null){
                        bitmap=Bitmap.createBitmap(W,H,Bitmap.Config.ARGB_8888);
                        bitmap.setDensity(Bitmap.DENSITY_NONE);
                        view.setImageBitmap(bitmap);
                    }
                    bitmap.setPixels(colors,0,W,0,0,W,H);
                    view.invalidate();
                    frames++;
                    status.setText((gpu?"GLES":"Arch")+"  •  480 × 288  •  Frames "+frames);
                    ready=true;
                    awaiting=false;
                    pump();
                });
            }
        } catch(EOFException e){
            if(frames==0)result="No Wayland frame received";
        } catch(IOException e){
            result="Display stopped • "+e.getMessage();
        } finally {
            if(p!=null && p.isAlive())p.destroy();
            process=null;
            final String message=result;
            runOnUiThread(()->{if(!closed){ready=false;awaiting=true;status.setText(message);}});
        }
    }

    @Override protected void onStop(){
        closed=true;
        Process p=process;
        if(p!=null) {
            writer.execute(()->{
                try {p.getOutputStream().close();} catch(IOException ignored){}
            });
        }
        writer.shutdown();
        if(!isFinishing())finish();
        super.onStop();
    }
}
