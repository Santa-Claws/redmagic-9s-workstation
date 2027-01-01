// Freestanding AArch64 init for a disposable in-memory Linux guest.
// All syscalls run inside that guest. Only the child executes Java.
typedef long I;
static I sys(I n, I a, I b, I c, I d, I e) {
  register I x0 asm("x0") = a, x1 asm("x1") = b, x2 asm("x2") = c,
                x3 asm("x3") = d, x4 asm("x4") = e, x8 asm("x8") = n;
  asm volatile("svc 0"
               : "+r"(x0)
               : "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x8)
               : "memory", "cc");
  return x0;
}
#define S(n, a, b, c, d, e) sys(n, (I)a, (I)b, (I)c, (I)d, (I)e)
#define msg(x) S(64, 1, x, sizeof(x) - 1, 0, 0)
static char* env[] = {"ANDROID_ROOT=/system",
                      "ANDROID_ART_ROOT=/apex/com.android.art",
                      "ANDROID_DATA=/data",
                      "ANDROID_I18N_ROOT=/apex/com.android.i18n",
                      "ANDROID_TZDATA_ROOT=/apex/com.android.tzdata",
                      "PATH=/system/bin:/apex/com.android.art/bin",
                      "TMPDIR=/data/local/tmp",
                      "BOOTCLASSPATH=" BCP,
                      "DEX2OATBOOTCLASSPATH=" DBCP,
                      "ANDROID_LOG_TAGS=*:i",
                      "CLASSPATH=/classes.dex",
                      0};
#ifdef RECEIPT
static char* args[] = {"/system/bin/app_process64",
                       "-Xint",
                       "/system/bin",
                       "Smoke",
                       "android.app.ActivityThread",
                       "android.content.pm.ApplicationInfo",
                       "android.os.Parcel",
                       "android.app.StartupProbe",
                       0};
#elif defined(APP)
static char* args[] = {"/system/bin/app_process64",
                       "-Xint",
                       "/system/bin",
                       "Smoke",
                       "android.app.ActivityThread",
                       "android.content.pm.ApplicationInfo",
                       "android.os.Parcel",
                       0};
#else
static char* args[] = {"/apex/com.android.art/bin/dalvikvm64",
                       "-Xint",
                       "-Xms16m",
                       "-Xmx128m",
                       "-cp",
                       "/classes.dex",
                       "Smoke",
                       "android.app.ActivityThread",
                       "android.content.pm.ApplicationInfo",
                       0};
#endif
void _start() {
  msg("ART-SMOKE init\n");
  if (S(40, "proc", "/proc", "proc", 0, 0) ||
      S(40, "sysfs", "/sys", "sysfs", 0, 0))
    goto fail;
  int status = -1;
  if (S(40, "binder", "/dev/binderfs", "binder", 0, 0)) goto fail;
  if (S(36, "/dev/binderfs/binder", -100, "/dev/binder", 0, 0)) goto fail;
  if (S(53, -100, "/dev/binder", 0666, 0, 0)) goto fail;
  if (S(36, "/dev/binderfs/hwbinder", -100, "/dev/hwbinder", 0, 0) ||
      S(53, -100, "/dev/hwbinder", 0666, 0, 0))
    goto fail;
  // Local guest logger. No host network or file descriptor passthrough.
  static char logbuf[8192];
  static struct {
    short family;
    char path[108];
  } address = {1, "/dev/socket/logdw"};
  I sock = S(198, 1, 2 | 2048 | 524288, 0, 0, 0);
  if (sock < 0 || S(200, sock, &address, sizeof(address), 0, 0)) goto fail;
  if (S(53, -100, address.path, 0666, 0, 0)) goto fail;
  I pid = S(220, 17, 0, 0, 0, 0);
  if (!pid) {
    // Drop guest GID and UID before exec. No system server or Android users.
    if (S(149, 10000, 10000, 10000, 0, 0) || S(147, 10000, 10000, 10000, 0, 0))
      goto fail;
    msg("ART-SMOKE exec\n");
    S(221, args[0], args, env, 0, 0);
    msg("ART-SMOKE exec error\n");
    S(93, 99, 0, 0, 0, 0);
  }
  if (pid < 0) goto fail;
  int dead = 0;
  while (1) {
    I len;
    while ((len = S(63, sock, logbuf, sizeof(logbuf), 0, 0)) > 0) {
      if (len <= 12) continue;
      for (int j = 12; j < len; j++)
        if (logbuf[j] < 32 && logbuf[j] != 10) logbuf[j] = ' ';
      S(64, 1, logbuf + 12, len - 12, 0, 0);
      msg("\n");
    }
    if (dead) break;
    if (S(260, pid, &status, 1, 0, 0) == pid)
      dead = 1;
    else {
      I delay[] = {0, 10000000};
      S(101, delay, 0, 0, 0, 0);
    }
  }
  if (!status) {
    msg("ART-SMOKE child-ok\n");
    goto done;
  }
fail:
  msg("ART-SMOKE failed\n");
done:
  // Power off this in-memory machine.
  S(142, 0xfee1dead, 672274793, 0x4321fedc, 0, 0);
  for (;;) {
  }
}
