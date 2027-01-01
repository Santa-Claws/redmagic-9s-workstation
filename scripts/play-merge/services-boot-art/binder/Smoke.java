// SPDX-License-Identifier: Apache-2.0
package android.app;
import android.content.pm.ApplicationInfo;
import android.os.Binder;
import android.os.IBinder;
import android.os.Parcel;
import android.os.Process;
import android.os.RemoteException;
import com.android.internal.os.BinderInternal;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class Smoke extends Binder {
  private static native boolean publish(Binder b);
  static final int LOOKUP = 101, TEST = 102, CALLBACK = 103, DONE = 104, METADATA = 105;
  static final String DESC = "test.art.ipc";
  static final CountDownLatch done = new CountDownLatch(1);
  static final Smoke target = new Smoke();
  static final Smoke context = new Smoke();
  static final Smoke callback = new Smoke();
  static volatile int peer;
  static void check(boolean ok) {
    if (!ok)
      throw new IllegalStateException();
  }
  @Override
  protected boolean onTransact(int code, Parcel in, Parcel out, int flags) throws RemoteException {
    if (code < LOOKUP || code > METADATA)
      return super.onTransact(code, in, out, flags);
    check((flags & IBinder.FLAG_ONEWAY) == 0 && Binder.getCallingPid() != Process.myPid()
        && Binder.getCallingPid() > 0);
    in.enforceInterface(DESC);
    if (this == callback) {
      check(code == CALLBACK && Binder.getCallingUid() == 10000 && Process.myUid() == 10001);
      peer = Binder.getCallingPid();
      check(in.readInt() == peer);
      in.enforceNoDataAvail();
      out.writeNoException();
      out.writeInt(Process.myPid());
      System.out.println("GUEST CALLBACK uid10000");
      return true;
    }
    check(Binder.getCallingUid() == 10001 && Process.myUid() == 10000);
    if (in.readInt() != Binder.getCallingPid())
      throw new SecurityException("unexpected peer");
    if (this == context) {
      check(code == LOOKUP);
      in.enforceNoDataAvail();
      out.writeNoException();
      out.writeStrongBinder(target);
    } else if (this == target && code == METADATA) {
      ProbeWire.respond(in, out);
    } else if (this == target && code == TEST) {
      ApplicationInfo a = in.readTypedObject(ApplicationInfo.CREATOR);
      check(a.uid == 10001 && a.flags == ApplicationInfo.FLAG_STOPPED
          && "test.art".equals(a.packageName));
      IBinder cb = in.readStrongBinder();
      in.enforceNoDataAvail();
      check(!(cb instanceof Binder));
      Parcel data = Parcel.obtain(), reply = Parcel.obtain();
      try {
        data.writeInterfaceToken(DESC);
        data.writeInt(Process.myPid());
        check(cb.transact(CALLBACK, data, reply, 0));
        reply.readException();
        check(reply.readInt() == Binder.getCallingPid());
        reply.enforceNoDataAvail();
      } finally {
        data.recycle();
        reply.recycle();
      }
      a.flags = 0;
      out.writeNoException();
      out.writeTypedObject(a, 0);
      out.writeInt(Process.myPid());
      System.out.println("GUEST SERVER uid10001");
    } else {
      check(this == target && code == DONE);
      in.enforceNoDataAvail();
      out.writeNoException();
      done.countDown();
    }
    return true;
  }
  static IBinder send(IBinder b, int code) throws Exception {
    check(b != null && !(b instanceof Binder));
    Parcel data = Parcel.obtain(), reply = Parcel.obtain();
    ApplicationInfo a = new ApplicationInfo();
    a.uid = Process.myUid();
    a.packageName = "test.art";
    a.flags = ApplicationInfo.FLAG_STOPPED;
    try {
      data.writeInterfaceToken(DESC);
      data.writeInt(Process.myPid());
      if (code == TEST) {
        data.writeTypedObject(a, 0);
        data.writeStrongBinder(callback);
      }
      check(b.transact(code, data, reply, 0));
      reply.readException();
      if (code == LOOKUP)
        b = reply.readStrongBinder();
      if (code == TEST) {
        ApplicationInfo copy = reply.readTypedObject(ApplicationInfo.CREATOR);
        check(copy != a && copy.flags == 0 && a.flags == ApplicationInfo.FLAG_STOPPED
            && copy.uid == 10001);
        check(peer != 0 && reply.readInt() == peer);
      }
      reply.enforceNoDataAvail();
      return b;
    } finally {
      data.recycle();
      reply.recycle();
    }
  }
  static void reject(IBinder t, String desc, int claimed) throws Exception {
    Parcel data = Parcel.obtain(), reply = Parcel.obtain();
    try {
      data.writeInterfaceToken(desc);
      data.writeInt(claimed);
      check(t.transact(LOOKUP, data, reply, 0));
      try {
        reply.readException();
        throw new IllegalStateException("accepted");
      } catch (SecurityException expected) {
      }
    } finally {
      data.recycle();
      reply.recycle();
    }
  }
  public static void main(String[] args) {
    try {
      go();
    } catch (Throwable e) {
      e.printStackTrace();
      System.exit(1);
    }
  }
  static void go() throws Exception {
    if (Process.myUid() == 10000) {
      System.load("/system/lib64/libfixture.so");
      check(publish(context));
      System.out.println("GUEST READY");
      check(done.await(40, TimeUnit.SECONDS));
      Thread.sleep(500);
    } else {
      check(Process.myUid() == 10001);
      IBinder root = null;
      for (int i = 0; i < 100 && root == null; i++) {
        Thread.sleep(100);
        root = BinderInternal.getContextObject();
      }
      IBinder t = send(root, LOOKUP);
      reject(root, "test.bad", Process.myPid());
      reject(root, DESC, -1);
      System.out.println("GUEST REJECT OK");
      CountDownLatch died = new CountDownLatch(1);
      t.linkToDeath(died::countDown, 0);
      send(t, TEST);
      ProbeWire.verify(t);
      send(t, DONE);
      check(died.await(12, TimeUnit.SECONDS) && !t.isBinderAlive());
      System.out.println("GUEST DEATH OK");
      System.out.println("GUEST IPC OK");
    }
  }
}
