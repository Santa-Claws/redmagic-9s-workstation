#!/usr/bin/env python3
"""Limit Java proxy subclassing to the three framework contracts used by GmsCompatLib."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, digest


def transform(frozen, before):
    check(digest(before) == "156c8a9851f69d3e9050c2a1b7160acf1c7922826c0485ea549b3fd0f5c9b454",
          "expected reviewed owner.py output")
    generator = "system/tools/aidl/generate_java_binder.cpp"
    media = "frameworks/base/media/java/android/media/MediaHTTPConnection.java"
    stock = (frozen / generator).read_bytes()
    original = (frozen / media).read_bytes()
    check(sha256(stock).hexdigest() == "6b3b84a7a499a915a5762bc85b429e4af1a2dc325cfc27a2967262550be54d5b",
          generator)
    check(sha256(original).hexdigest() == "7b1c3d3a2a2b3465bbd944d1aecb3797db4d5c9509d2e022904b748480683431",
          media)
    after = before.copy()
    after[media] = original
    # Start with Lineage, retaining the stock private mRemote and package-only transaction codes.
    new = stock.replace(b"  this->modifiers = PRIVATE | STATIC;\n  this->what = Class::CLASS;\n"
                        b'  this->type = interfaceType->GetCanonicalName() + ".Stub.Proxy";',
                        b'''  const auto& name = interfaceType->GetCanonicalName();
  const bool allowSubclass = name == "android.app.IActivityManager" ||
                             name == "android.content.pm.IPackageManager" ||
                             name == "com.android.internal.telephony.ICarrierConfigLoader";
  this->modifiers = (allowSubclass ? PUBLIC : PRIVATE) | STATIC;
  if (allowSubclass) {
    this->comment = "/** @hide */";
  }
  this->what = Class::CLASS;
  this->type = name + ".Stub.Proxy";''')
    new = new.replace(b'  ctor->name = "Proxy";', b'''  ctor->name = "Proxy";
  if (allowSubclass) {
    ctor->modifiers = PROTECTED;
  }''')
    check(new.count(b"allowSubclass") == 4, "unexpected generator structure")
    after[generator] = new
    return after


if __name__ == "__main__":
    run_stage(transform, __doc__)
