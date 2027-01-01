package org.redmagicworkstation.archterminal;

import android.app.Activity;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public final class Terminal extends Activity {
    private static final int INK=0xff0c141e, MINT=0xff64efd0, TEXT=0xffdef0fa, PANEL=0xff192a38;
    private LinearLayout layout;
    private ScrollView scroll;
    private ImageView preview;
    private PlainOutput filter = new PlainOutput();
    private TextView status, output;
    private EditText input;
    private Button toggle;
    private CheckBox checkMirror, trial;
    private static final String MIRROR="mirror.math.princeton.edu";

    private static byte[] fetch(String suffix, int size) throws IOException {
        String url="https://"+MIRROR+"/pub/archlinuxarm/aarch64/core/bash-5.3.20-1-aarch64.pkg.tar.xz"+suffix;
        javax.net.ssl.HttpsURLConnection c=(javax.net.ssl.HttpsURLConnection)new java.net.URL(url).openConnection();
        c.setInstanceFollowRedirects(false);
        c.setConnectTimeout(10000);
        c.setReadTimeout(15000);
        c.setUseCaches(false);
        try {
            int code=c.getResponseCode();
            if(code!=200)throw new IOException("Mirror HTTP "+code);
            try(DataInputStream stream=new DataInputStream(c.getInputStream())){
                byte[] data=new byte[size];
                stream.readFully(data);
                if(stream.read()!=-1)throw new IOException("Unexpected size");
                return data;
            }
        } finally { c.disconnect(); }
    }
    private volatile Process shell;
    private volatile boolean closed;
    private boolean starting;
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private int dp(int n) {return (int)(n*getResources().getDisplayMetrics().density+.5f);}
    private TextView text(String label,int size,int color) {
        TextView v=new TextView(this);
        v.setText(label);
        v.setTextColor(color);
        v.setTextSize(size);
        v.setTypeface(Typeface.MONOSPACE);
        return v;
    }
    private GradientDrawable panel(int color) {
        GradientDrawable shape=new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(10));
        return shape;
    }
    private Button button(LinearLayout row,String title, Runnable action) {
        Button b=new Button(this);
        b.setText(title);
        b.setAllCaps(false);
        b.setTextSize(13);
        b.setBackground(panel(PANEL));
        b.setTextColor(MINT);
        b.setMinWidth(0);
        b.setPadding(dp(6),0,dp(6),0);
        b.setOnClickListener(v->action.run());
        LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(0,dp(44),1);
        params.setMargins(dp(3),0,dp(3),0);
        row.addView(b,params);
        return b;
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        layout=new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(INK);
        layout.setOnApplyWindowInsetsListener((v,w)->{
            android.graphics.Insets i=w.getInsets(WindowInsets.Type.systemBars() |
                    WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(i.left+dp(14),i.top+dp(14),i.right+dp(14),i.bottom+dp(12));
            return w;
        });
        layout.addView(text("TIRO   /   ARCH LINUX ARM",16,MINT));
        status=text("Offline    •    Ready to start",13,0xff9ab7ce);
        status.setPadding(0,dp(6),0,dp(12));
        layout.addView(status);
        trial=new CheckBox(this);
        trial.setText("Trial Arch • separate home for this session");
        trial.setTextColor(MINT);
        trial.setSaveEnabled(false);
        layout.addView(trial);
        checkMirror=new CheckBox(this);
        checkMirror.setText("Check signed Bash package via Android");
        checkMirror.setTextColor(TEXT);
        checkMirror.setSaveEnabled(false);
        trial.setOnCheckedChangeListener((v,on)->{
            if(on)checkMirror.setChecked(false);
            if(!starting)status.setText((on?"Offline trial":"Offline")+"    •    Ready to start");
        });
        checkMirror.setOnCheckedChangeListener((v,on)->{
            if(on)trial.setChecked(false);
            if(!starting)status.setText((on?"Mirror check":"Offline")+"    •    Ready to start");
        });
        layout.addView(checkMirror);
        if(Options.WAYLAND){
            LinearLayout row=new LinearLayout(this);
            button(row,"Wayland grid",()->{
                if(!starting && shell==null)startActivity(new android.content.Intent(this,WaylandActivity.class));
                else status.setText("End this session before testing Wayland");
            });
            if(Options.SCENE)button(row,"Wayland GPU",()->{
                if(starting || shell!=null){status.setText("End this session before testing Wayland");return;}
                new android.app.AlertDialog.Builder(this).setTitle("Wayland GPU scene")
                    .setMessage("Give the offline trial temporary GPU and DMA heap access. Tap or drag the sun. Home ends the session.")
                    .setNegativeButton("Cancel",null).setPositiveButton("Run",(dialog,which)->
                        startActivity(new android.content.Intent(this,WaylandActivity.class).putExtra("gpu",true))).show();
            });
            if(Options.WESTON)button(row,"Weston",()->{
                if(starting || shell!=null){status.setText("End this session before testing Weston");return;}
                startActivity(new android.content.Intent(this,WaylandActivity.class).putExtra("weston",true));
            });
            layout.addView(row);
        }
        scroll=new ScrollView(this);
        output=text("Local Bash console\n\nStart opens your persistent home as tiro.\nThe launcher needs Magisk access.\nBash stays offline. The optional check downloads 1.8 MB using Tiro Arch Terminal’s Android network settings. Arch verifies the package without installing it.\n",13,TEXT);
        output.setTextIsSelectable(true);
        output.setPadding(0,dp(10),0,dp(10));
        LinearLayout content=new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.addView(output);
        preview=new ImageView(this);
        preview.setAdjustViewBounds(true);
        preview.setScaleType(ImageView.ScaleType.FIT_CENTER);
        preview.setContentDescription("Arch GPU preview of sunset over mountains");
        preview.setVisibility(View.GONE);
        content.addView(preview,new LinearLayout.LayoutParams(-1,-2));
        scroll.addView(content);
        layout.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        input=new EditText(this);
        input.setSingleLine(true);
        input.setTypeface(Typeface.MONOSPACE);
        input.setTextColor(TEXT);
        input.setTextSize(15);
        input.setHintTextColor(0xff91a8bf);
        input.setHint("Enter a command");
        input.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS|
                InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        input.setImeOptions(EditorInfo.IME_ACTION_SEND|EditorInfo.IME_FLAG_NO_EXTRACT_UI|
                EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        input.setSaveEnabled(false);
        input.setEnabled(false);
        input.setOnEditorActionListener((v,action,event)->{
            if(event!=null && event.getAction()!=KeyEvent.ACTION_DOWN) return true;
            submit();
            return true;
        });
        layout.addView(input,new LinearLayout.LayoutParams(-1,dp(54)));
        LinearLayout row=new LinearLayout(this);
        toggle=button(row,"Start",()->{if(shell==null) start(false); else stop();});
        if(Options.GPU)button(row,"GPU test",()->{
            if(starting || shell!=null)return;
            new android.app.AlertDialog.Builder(this).setTitle("Offline trial GPU check")
                .setMessage("Run an offline test with temporary access to the GPU, DMA heap and a memory snapshot. It exits automatically.")
                .setNegativeButton("Cancel",null).setPositiveButton("Run",(dialog,which)->start(true)).show();
        });
        button(row,"Ctrl+C",()->send("\u0003"));
        button(row,"Clear",this::clearOutput);
        Button run=button(row,"Send",this::submit);
        run.setBackground(panel(MINT));
        run.setTextColor(INK);
        layout.addView(row);
        setContentView(layout);
    }

    private void submit() {
        if(shell==null)return;
        String line=input.getText().toString();
        input.setText("");
        send(line+"\n");
    }

    private void send(String data) {
        Process p=shell;
        if(p==null)return;
        io.execute(()->{
            try {
                p.getOutputStream().write(data.getBytes(StandardCharsets.UTF_8));
                p.getOutputStream().flush();
            } catch(IOException ignored) {}
        });
    }

    private void append(String data) {
        if(closed)return;
        output.append(filter.filter(data));
        if(output.length()>24000) output.setText(output.getText().subSequence(output.length()-18000,output.length()));
        scroll.post(()->scroll.scrollTo(0,output.getBottom()));
    }

    private void clearOutput() {
        output.setText("");
        preview.setImageDrawable(null);
        preview.setVisibility(View.GONE);
    }

    private void readGpu(BufferedReader reader) throws IOException {
        String line;
        while((line=reader.readLine())!=null) {
            if(!line.equals("TIRO_FRAME_1")) {
                final String message=line+"\n";
                runOnUiThread(()->append(message));
                continue;
            }
            // Only the fixed diagnostic can send a preview. No image codec or file access.
            char[] encoded=new char[512000];
            int pos=0;
            while(pos<encoded.length) {
                int n=reader.read(encoded,pos,encoded.length-pos);
                if(n<0)throw new EOFException();
                pos+=n;
            }
            if(!"".equals(reader.readLine()))throw new IOException("Frame size");
            byte[] rgba=java.util.Base64.getDecoder().decode(new String(encoded));
            if(rgba.length!=480*200*4)throw new IOException("Pixel count");
            int[] colors=new int[480*200];
            for(int y=0;y<200;y++)for(int x=0;x<480;x++){
                int i=((199-y)*480+x)*4;
                colors[y*480+x]=0xff000000|((rgba[i]&255)<<16)|((rgba[i+1]&255)<<8)|(rgba[i+2]&255);
            }
            android.graphics.Bitmap bmp=android.graphics.Bitmap.createBitmap(colors,480,200,android.graphics.Bitmap.Config.ARGB_8888);
            runOnUiThread(()->{
                if(closed)return;
                append("Arch GPU preview    •    480 × 200\n");
                preview.setImageBitmap(bmp);
                preview.setVisibility(View.VISIBLE);
                scroll.post(()->scroll.fullScroll(View.FOCUS_DOWN));
            });
        }
    }

    private void start(boolean gpu) {
        if(starting || shell!=null)return;
        String path=getApplicationInfo().nativeLibraryDir+"/libtiro.so";
        if(!path.matches("/data/app/[a-zA-Z0-9_./~=+-]+/lib/arm64/libtiro[.]so") || !new File(path).canExecute()) {
            status.setText("Launcher unavailable");
            return;
        }
        final boolean verify=!gpu && checkMirror.isChecked();
        final boolean useTrial=!verify && trial.isChecked();
        final String mode=gpu?"GPU test":verify?"mirror check":useTrial?"offline trial":"offline";
        trial.setEnabled(false);
        checkMirror.setEnabled(false);
        starting=true;
        filter=new PlainOutput();
        toggle.setEnabled(false);
        status.setText("Starting "+mode+" session…");
        clearOutput();
        new Thread(()->{
            Process p=null;
            try {
                byte[] pkg=verify?fetch("",1825508):null;
                byte[] sig=verify?fetch(".sig",566):null;
                if(closed)return;
                String arg=gpu?" gpu":verify?" verify":useTrial?" trial":"";
                ProcessBuilder b=new ProcessBuilder("/product/bin/su","-c","exec "+path+arg);
                b.redirectErrorStream(true);
                b.environment().clear();
                b.environment().put("PATH","/system/bin:/product/bin");
                p=b.start();
                shell=p;
                if(closed) {p.destroy();return;}
                try(Reader r=new InputStreamReader(p.getInputStream(),StandardCharsets.UTF_8)){
                    BufferedReader reader=new BufferedReader(r);
                    String first=reader.readLine();
                    if(verify && "Verifier ready / UID 65532".equals(first)){
                        try(OutputStream out=p.getOutputStream()){
                            out.write(pkg);
                            out.write(sig);
                        }
                    }
                    boolean ready=!gpu && !verify && "Arch Linux ARM  /  UID 65532".equals(first);
                    runOnUiThread(()->{
                        if(first!=null)append(first+"\n");
                        if(ready && !closed){
                            status.setText((useTrial?"Offline trial":"Offline")+"    •    tiro    •    UID 65532");
                            input.setEnabled(true);
                            toggle.setText("End");
                            toggle.setEnabled(true);
                        }
                    });
                    if(gpu)readGpu(reader);
                    char[] buf=new char[2048];
                    int n;
                    while(!gpu && (n=reader.read(buf))!=-1) {
                        String part=new String(buf,0,n);
                        runOnUiThread(()->append(part));
                    }
                }
                int result=p.waitFor();
                if(verify)runOnUiThread(()->append(result==0?"Check complete. No package installed.\n":"Verification failed.\n"));
            } catch(Exception ex) {
                runOnUiThread(()->append("Session error: "+ex.getClass().getSimpleName()+"\n"));
            } finally {
                if(p!=null && p.isAlive())p.destroy();
                shell=null;
                runOnUiThread(()->{
                    starting=false;
                    if(!closed) {
                        input.setEnabled(false);
                        input.setText("");
                        toggle.setText("Start");
                        toggle.setEnabled(true);
                        checkMirror.setChecked(false);
                        trial.setChecked(false);
                        trial.setEnabled(true);
                        checkMirror.setEnabled(true);
                        status.setText("Session closed    •    Offline");
                    }
                });
            }
        },"arch-session").start();
    }
    private void stop() {
        Process p=shell;
        if(p==null)return;
        io.execute(()->{
            try {p.getOutputStream().close();} catch(IOException ignored) {}
        });
    }
    @Override protected void onDestroy() {
        closed=true;
        stop();
        io.shutdown();
        super.onDestroy();
    }
}
