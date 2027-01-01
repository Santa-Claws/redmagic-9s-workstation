// SPDX-License-Identifier: Apache-2.0
#include <android_util_Binder.h>
#include <binder/Binder.h>
#include <binder/IPCThreadState.h>
#include <binder/ProcessState.h>
extern "C" JNIEXPORT jboolean JNICALL
Java_android_app_Smoke_publish(JNIEnv* env, jclass, jobject obj) {
  auto ib = android::ibinderForJavaObject(env, obj);
  if (!ib || !ib->localBinder()) return false;
  auto local = android::sp<android::BBinder>::fromExisting(ib->localBinder());
  android::IPCThreadState::self()->setTheContextObject(local);
  return android::ProcessState::self()->becomeContextManager();
}
