#!/usr/bin/env python3
"""Restore Lineage runtime defaults and restrict scope delivery in the disabled host stage."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, remove, replace_block
from dormant import SERVER, PM, JAVA, ENTRY, LIB, INIT, REGISTRY

APP = JAVA + 'android/app/'
AM = APP + 'ActivityManager.java'
GMS = JAVA + 'com/android/internal/gmscompat/GmsHooks.java'
PMS = PM + 'PackageManagerService.java'
IMPL = JAVA + 'com/android/internal/pm/parsing/pkg/PackageImpl.java'
BIND = SERVER + 'ext/PackageManagerHooks.java'
RESTORE = (
    APP + 'ApplicationErrorReport.java',
    SERVER + 'am/AppNotRespondingDialog.java',
    SERVER + 'am/ProcessErrorStateRecord.java',
    SERVER + 'am/AppErrors.java',
    SERVER + 'am/StackTracesDumpHelper.java',
    SERVER + 'am/ErrorDialogController.java',
    SERVER + 'appop/AppOpsService.java',
    PM + 'UserManagerService.java',
    PM + 'PackageManagerServiceUtils.java',
    PM + 'parsing/PackageCacher.java',
    PM + 'ShortcutParser.java',
)

INPUT = {
    AM: '9d49d5389bd879d45a4d8e9b5fed753f07579fd02dcb0fa2a3041d61d0f07e4d',
    GMS: '4b0d40d9952a75cceed0a624cd0c7ee820e3ac90eafb7c62188d45b6f6b6560f',
    PMS: '42e9d8088c00f499fa46903355b6ab346fa3c5397b5cd234ece3dfa9f8c82cd2',
    IMPL: 'fdd46a372eda99d52cc97f95a2b5a4b3ae7febeaf5712999b5c7b27103620482',
    BIND: '73077c7930054fa36c14d095a5c2e2bdaf4d1ab5ca0d07993c969e2221936429',
    ENTRY: 'a445a6f5907c677935da718096eaf853996f0af5df63811c9ebe835a5350cba3',
    LIB: 'a1f4b8452d4207d12c6bb7ed9f4894023bc9f8f144696a5c5249bf31347287e4',
    INIT: '0094c9d9eb55cec7fbf5608e0384b8f794ec25c1ceeefe276d713fcbb308d133',
    REGISTRY: '55fd1bf4c7fa0156cd47af3429303a667553358294d03a44132d2686925b80e4',
    RESTORE[0]: '7497bb18ce9efef70bc13b52bb6c79dbefffcd477ca8a237393efb394c50167b',
    RESTORE[1]: '5835eecd559fee001570d3627f553bd5cbd764b0156ff90b72de811d2ad08a6a',
    RESTORE[2]: '68110ecce81a38bb17bc0ff32fa8ec6da2676be666a13337208396920ac87c79',
    RESTORE[3]: '16da21b15c26a4f702fb7330621898af2b3b09b9e0b938cb462d8696224c448a',
    RESTORE[4]: 'bff89dbfa2386dfeca9f369efe0018230a66163c35fe3f2104180e66c7fa7d0e',
    RESTORE[5]: '190471d6c1e9388889a0555a3e6f0d05798d93a35fb0ec4edddd981e7f0d36dc',
    RESTORE[6]: 'ed4831e35daff254480e7b51b159cda45a57bca42a7b50a8d54614f36661f95e',
    RESTORE[7]: '66838a759e19730f3b92742ae80e48c2857d3c5e8c491854e0f73a082e7a9acc',
    RESTORE[8]: '92f496b9da96b860d53a694f2b3f5b00f24b08e7869d118dcfad001767e8834b',
    RESTORE[9]: 'a5bfa5689c7af337a5938e048f644ba554ebb5c1381c14d54563df42778f9e79',
    RESTORE[10]: '30fd7e0363f213dfc8ba86c9890f10b020fc3445c62723922e2ea1fc89a39399',
}

STOCK = {
    PMS: '0863ab42cfbdb4fecd45bf3f2a1a1a647b1f8936ffe723c9fda68e63e64bc981',
    IMPL: 'a07d839ec6a66a98128ea0331722b6b40d63fe5cb9e5d55779c76c42253dde4a',
    RESTORE[0]: 'eadb043ff88b696a5aceef89e7bad3e8f7d6059e106350f713a730203f95b6d9',
    RESTORE[1]: 'd22bf7c8afb69748f2442616e8bcf7353f3809ebb4f4168b0692a1525a642dc4',
    RESTORE[2]: 'c8c9125533272fce2adac242aa50a2b8d3cf34877ff979adee00d9166ce59229',
    RESTORE[3]: '357553a2fa357347793fe69337a4e6c7d179d9a90e0f5c8dddcff5b1de15e69e',
    RESTORE[4]: '6c806f0c063208c21397e690913e6dece94b5389fea9c3b3f82fba48d8259411',
    RESTORE[5]: 'dbde47a7a0450e267ce6500f8727ac5627dd503745c3fa6484693d940864364c',
    RESTORE[6]: '81b8e698f6340b6b33b02282cea3b208d165d986c7b519e06309b8452c0d2d3c',
    RESTORE[7]: 'ad3ba90437e0c1ff7113986eb1e5a7a0a3d66e790b3e1fb05f5209ad2d85c83e',
    RESTORE[8]: '9981a5f33c8c87c09ad05ef39507ff87ad23273c8589337d4e59a2f20c77925e',
    RESTORE[9]: 'f08317b73c49580640d4647bb7b74507b97299f613d65f63fdf424f91c652c09',
    RESTORE[10]: '9b704c614e7e861e2bb113657d554a1b40bdb8ffdc9da50b525e5d69af843250',
}


def restore_cache(data, original):
    first = b'                        pm.hasCacheDir() ? new PackageCacher('
    replacement = b'                        new PackageCacher(pm.mCacheDir, pm.mPackageParserCallback),'
    check(replacement in original, PMS)
    data = replace_block(data, first, b'\n', replacement)
    start = b'            mCacheDir = PackageManagerServiceUtils.preparePackageParserCache('
    stop = b'            mCacheDir = cacheDir;'
    pos = original.index(start)
    data = replace_block(data, b'            File cacheDir = PackageManagerServiceUtils.preparePackageParserCache(',
                         stop, original[pos:original.index(b'\n\n', pos)])
    data = remove(data, stop)
    return replace_block(data, b'    boolean hasCacheDir() {', b'    PackageProperty getPackageProperty() {')


def restore_parser(data, original):
    start = original.index(b'        int providersSize = providers.size();')
    end = b'        int servicesSize = services.size();'
    stock = original[start:original.index(end, start)]
    check(b'ComponentMutateUtils.setPackageName(providers.get(index), this.packageName);' in stock, IMPL)
    data = replace_block(data, b'        final String legacyVanadiumPkgName = ', end, stock)
    data = remove(data, b'import java.util.Objects;\n')
    # Keep the cache constructor and hideAsFinal calls. Only the extra early call is removed.
    return replace_block(data, b'    public PackageImpl hideAsParsed() {', b'        return this;',
                         b'    public PackageImpl hideAsParsed() {\n        assignDerivedFields();\n')


def scope_only(data):
    for line in (b'import android.location.HookedLocationManager;\n',
                 b'import com.android.server.pm.permission.SpecialRuntimePermUtils;\n',
                 b'import static java.util.Objects.requireNonNull;\n\n'):
        data = remove(data, line)
    return replace_block(data, b'        Computer pmComputer = pm.snapshotComputer();',
                         b'        var b = new Bundle();', b'''        if (packageName == null || packageName.isEmpty()) {
            return null;
        }
        Computer pmComputer = pm.snapshotComputer();
        PackageStateInternal pkgState = pmComputer.getPackageStateInternal(packageName);
        if (pkgState == null || pkgState.getAppId() != appId || pkgState.getPkg() == null) {
            return null;
        }

        var state = pkgState.getUserStateOrDefault(userId);
        if (!state.isInstalled() || state.isHidden()) {
            return null;
        }
        ApplicationInfo appInfo = pmComputer.getApplicationInfo(packageName, 0L, userId);
        if (appInfo == null || appInfo.uid != callingUid) {
            return null;
        }
        GosPackageState gosPs = GosPackageStatePmHooks.getFiltered(pmComputer, pkgState,
                state.getGosPackageState(), callingUid, callingPid, userId);
        int[] flagsArr = new int[AppBindArgs.FLAGS_ARRAY_LEN];

''')


def transform(frozen, before):
    for path, expected in INPUT.items():
        check(path in before and sha256(before[path]).hexdigest() == expected, path)
    stock = {}
    for path, expected in STOCK.items():
        source = frozen / path
        check(source.resolve(strict=True).is_relative_to(frozen.resolve(strict=True)), path)
        stock[path] = source.read_bytes()
        check(sha256(stock[path]).hexdigest() == expected, path)
    after = dict(before)
    for path in RESTORE:
        after[path] = stock[path]

    am = before[AM]
    for field in (b'        /** @hide */\n        @Nullable\n        public String tracesFilePath;\n\n',
                  b'            dest.writeString(tracesFilePath);\n',
                  b'            tracesFilePath = source.readString();\n'):
        am = remove(am, field)
    after[AM] = am
    hooks = replace_block(before[GMS], b'    static class UncaughtExceptionPreHandler implements ',
                          b'    // ContextImpl#getSystemService(String)')
    for name in (b'android.app.Application', b'android.app.ApplicationErrorReport',
                 b'android.content.pm.ApplicationInfo', b'android.os.DeadSystemRuntimeException'):
        hooks = remove(hooks, b'import ' + name + b';\n')
    after[GMS] = remove(hooks, b'        Thread.setUncaughtExceptionPreHandler(new UncaughtExceptionPreHandler());\n\n')

    pms = restore_cache(before[PMS], stock[PMS])
    pms = remove(pms, b'import com.android.server.pm.permission.SpecialRuntimePermUtils;\n')
    # A missing component must still be rejected even for callers supplying the donor flag.
    pms = remove(pms, b'\n                            && (setting.getEnabledFlags() & PackageManager.SKIP_IF_MISSING) == 0')
    # Keep the interface and permission check. No per-user skip list survives ID reuse.
    after[PMS] = remove(pms, b'            SpecialRuntimePermUtils.skipAutoGrantsForPackage(packageName, userId, permissions);\n')
    after[IMPL] = restore_parser(before[IMPL], stock[IMPL])
    after[BIND] = scope_only(before[BIND])
    return after


if __name__ == '__main__':
    run_stage(transform, __doc__)
