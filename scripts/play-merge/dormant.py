#!/usr/bin/env python3
"""Return package policy and Settings to Lineage defaults for the disabled host overlay."""
from hashlib import sha256
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, remove
from trust import JAVA, ENTRY, LIB

SERVER = 'frameworks/base/services/core/java/com/android/server/'
PM = SERVER + 'pm/'
PROCESS = SERVER + 'am/ProcessList.java'
SETTINGS = 'packages/apps/Settings/'
SRC = SETTINGS + 'src/com/android/settings/'
STRINGS = SETTINGS + 'res/values/strings_ext.xml'
PARSER = JAVA + 'com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java'
THREAD = JAVA + 'android/app/ActivityThreadHooks.java'
FILTER = PM + 'AppsFilterImpl.java'
STATE = PM + 'GosPackageStatePermissions.java'
LEGACY = PM + 'permission/LegacyPermissionManagerService.java'
INIT = PM + 'ext/PackageExtInit.java'
HOOKS = PM + 'ext/PackageHooks.java'
REGISTRY = PM + 'ext/PackageHooksRegistry.java'
CLIENT = PM + 'ext/GmsCompatPkgParsingHooks.java'

# Includes the unmodified library as a guard against applying this to a configured build.
INPUT = {
    PROCESS: 'fe26eceb07787da5f2a2990b811c5a556b1a11fe5ce4935aeb18a49c3a9382a4',
    SERVER + 'am/ActiveServices.java': '0f59443aefb2c724db24b77b679b20e16d83b0c872138b6e5f7cbf66f378c278',
    SERVER + 'pdb/PersistentDataBlockService.java': '88df09e38c2275b41a5fc240218e5fb48f3c2e275ddd0ec1a3fa15085cd16eef',
    SERVER + 'wm/ActivityStarter.java': 'c9b53d735cd41fe293ac9836f46bbe63c62c1d0274858b9bc15542c33f4f41e8',
    SERVER + 'wm/ActivityTaskManagerService.java': 'ca3acd9616e05aee432643ee6f42adf8429ad952be24d879cbbe391fcf051323',
    LIB: 'a1f4b8452d4207d12c6bb7ed9f4894023bc9f8f144696a5c5249bf31347287e4',
    ENTRY: '9cfb630459922a0eb2ae4865e8006aab03f95268a10fa1fbf019ea7b11e1fe81',
    PARSER: '9d380c6b3e367b90d929ff283fea6f2cb7e7483c04467ccc74b409ec7619a630',
    THREAD: '60d47538aba81e56c3bb2ebc316830f4a7987e50738fa422b165f395af041bf8',
    FILTER: '7900204d4abe4ca028f07475a9b4160db1979bb7134a83305170af89b0615929',
    STATE: '4f10cc4e1166f1a7f5a9be4d95ea08fef84352cdef0f82699162210aa5345429',
    LEGACY: '5782ca77ae0fed651acde5c0fa4d6722b2dbf8f1975dae93ab57dd16727d0057',
    INIT: 'e8a5f460a9ae6f61c32e328c18902ffdc8a0885518d25a1112765ebaecfa561b',
    HOOKS: 'd8d236529d764229e47448363784c7eb0e50ee729afaff3b9918ae6421403740',
    REGISTRY: '395b9f10202b5bb2f78555382e6a4b820ef104ecd8f700605743c843f069a506',
    CLIENT: 'abdeb319373d8990e0ae95c8dd47366810d1294807cebe6e54526a89e400259f',
    STRINGS: '026b8181f81a7e74cee6b503a40ca31367e29c045e25a9d0295d5341dea5214f',
    SETTINGS + 'AndroidManifest.xml': '697de652842f6feb9d80b5c1bddd6d500af3848cd82f53d32a12470026d0414a',
    SETTINGS + 'res/values/attrs.xml': '217141f8f90747e2528e20ee8047f42357d8a26da3410e228b266f8b3dd62df3',
    SETTINGS + 'res/values/strings_app_exploit_protection.xml': 'a57954c7d718e88f121892f5a24a87e0f66fc0fbaf4709d54ffb4a2433859bd8',
    SRC + 'Settings.java': '9fab33992cce6527815d7491b83857ead292bad0933890ce65e71e6d8ad48477',
    SRC + 'applications/AppManagePlayIntegrityApi.kt': '63cb5fc24360d7733552f3976d8a79d7b57ee75197e5d64005405ad6a95d7437',
    SRC + 'applications/AswAdapter.kt': '2fdcd8aca566830e80e116c346d44d9cb836f9b14835d764af5f5a3434a30e72',
    SRC + 'applications/AswAppInfoFragment.java': '5dcdab9cea72250a38210d1b65e3cb6644d1563256c8cd1b949e7b2ca837be48',
    SRC + 'applications/AswAppListPrefController.java': 'bced1e60a36f938d1ad116886d02650cf97af007b31d6ff24101173cd8ccefaf',
    SRC + 'applications/appinfo/RadioButtonAppInfoFragment.java': '580883bcb11b78b43fef6bf53e54f961a2d57a62395610fe747d3e4cf54253e1',
    SRC + 'core/PreferenceControllerListHelper.java': '176cad3af612c404b0cb76eff14253ae1ce8aeb5b27dedcfdb56f5e72cc35a38',
    SRC + 'core/PreferenceXmlParserUtils.java': '5170f453f40f1bede5d07d174b69796abaefd70c07d80e54e8342cb9c67b09f7',
    SRC + 'core/gateway/SettingsGateway.java': '2c8cb19b2a516fceb054dac8b09083eaf1eb01572ffe41505f955c9a168a93dd',
    SRC + 'ext/AbstractListPreferenceController.java': '0efcb6b197401525340639e223350ab927d7be501ea4b5e1e0f855d708525bda',
    SRC + 'ext/AbstractTogglePrefController.java': '693597bd74b83f9eb133db9c73ac39531681d842eb5e86ca88c562447d319b72',
    SRC + 'ext/AppPrefUtils.java': '8d4c13da23a1dc9c5bf3d40fdba5f61a4343b0d245d5ba5f746048dd7d46b301',
    SRC + 'ext/BoolSettingFragment.java': '18e14206d420afa981faedb328ecd4c3c185300fc08fd2fb743d6a151f55ba8c',
    SRC + 'ext/BoolSettingFragmentPrefController.java': '1eca26e7db0e786a3dbe3b4a0dc418539fe7652b6f2ce16ba18a6f3d417b302d',
    SRC + 'ext/BoolSettingPrefController.java': 'c8577fef5c4236116743f9b92786fe21795ba96cde075933ce9607788fbc8f88',
    SRC + 'ext/ExtSettingControllerHelper.java': '9e0e6ff94143d11980b87b5addaa9975de681b54c21075c76ee5237b18395437',
    SRC + 'ext/ExtSettingFragmentPrefController.java': '6bbf8a945551cb1e38d5eb33e06415903fdf4d7125c23c670bce572fee617c7d',
    SRC + 'ext/ExtSettingPrefController.java': '7a595fbe02b43358eb2cbccb75f14688123486a8d578cb49533be8af514f1927',
    SRC + 'ext/FragmentPrefController.java': '573c8d14deccdb36b94951f5f3d5b5c99fa489431a0b2b30b9e4d6b1fb8d6acb',
    SRC + 'ext/IntSettingPrefController.java': '42309a52cdeff0f64cd0f11c6d2b7fec4239208e0183a5f42cf9a9bcfa7b576a',
    SRC + 'ext/RadioButtonPickerFragment2.java': 'c4d7dfcded6a0cc12c5d56370a142a485627d9c6636fd355f8bb51a56106d086',
    SRC + 'spa/SettingsSpaEnvironment.kt': '57c9cc98b583b82ee89a838a241b3e79c30c7524e82d83ab4cb5a75251c42abe',
    SRC + 'spa/app/appinfo/AppInfoSettings.kt': '8f125495f7dc01391fb9a77c40ed84915d091098e775e7a4c9869c04a3cfa8f4',
    SRC + 'spa/app/appinfo/AswAppList.kt': '8c9bf4200e6290e7206ac6738580a4721cb26086f998158981d13b9f45fac9bf',
    SRC + 'spa/app/appinfo/AswPreference.kt': '83af47c997c92c15d8e8b5f775803725f72eb64636be3c2f7c3a35f8ce842604',
    SRC + 'spa/app/appinfo/PackageInfoPresenter.kt': '7fbede8c2b302e12f85f1fe57030141d1cc792904ed74a1d8ffd0eb79ef65404',
    SRC + 'widget/RadioButtonPickerFragment.java': '09a9608a334fbf770f8cd3e77ba5f16ee39aeca252a314d94f276693c3315d25',
}
STOCK = {
    PROCESS: '93d5210ae9a4b72e1ea4e82ecc48d369de74bab481bed18cf3ba227e2defa699',
    SERVER + 'am/ActiveServices.java': '47f1d84a31b4d873e1d7145678774d8d270ba637056cdb35aa993348c69fed5f',
    SERVER + 'pdb/PersistentDataBlockService.java': 'cc75751e972fb724b28212f3b68bb27856a6cd34d9d0a002ec98507be4a4b3cb',
    SERVER + 'wm/ActivityStarter.java': 'f4e8c4b17876b014e3d921c77af75b2d85c932280d399cfae0982725ee6d8694',
    SERVER + 'wm/ActivityTaskManagerService.java': 'd80286a2e919d52f8b400bd6689146aa7423324a4578d0df6640cabb68ea1c6f',
    FILTER: '64dcde3911fbde75f144b3dda650e59f0279c2fc0ca7acac268879107a2e9af8',
    LEGACY: '49f343f335f8cd739ff030b8134db3a571e7c3f1a58839596df92e474e133e01',
    SETTINGS + 'AndroidManifest.xml': '14713c9f9abb673f74b3c33c62197e6a6c81bbe22aae05ed57c25fee2b0f6312',
    SETTINGS + 'res/values/attrs.xml': '07d3091cbff65ff1dc84730790af6763e1203462abaa3124e056d6bc4ba797a8',
    SRC + 'Settings.java': 'cc8a42764748f852171fe5aab25d602de945b8ac8173679f76c32b6aa9537721',
    SRC + 'core/PreferenceControllerListHelper.java': 'bc68101cde1d3f3988a2b9484a9c772f15ea56251cdc6dae5daa09a877417f8f',
    SRC + 'core/PreferenceXmlParserUtils.java': '78e425a3a3867c71984a23479ae06e3d662df03b197a5ae2ea24b7ddbfff3b9b',
    SRC + 'core/gateway/SettingsGateway.java': '8538376a73ffaf1b4e850277c161a38a3e39d244c013ab02c60bb5017ad94e35',
    SRC + 'spa/SettingsSpaEnvironment.kt': 'e1923c83d1c255af331ce5fdb1525fa8c8978ed23c9229567eee291f2064c0f7',
    SRC + 'spa/app/appinfo/AppInfoSettings.kt': '384f64becdfb564deffbe1a30fa1aa8e5af782895553f5d1da3708d575c7032e',
    SRC + 'spa/app/appinfo/PackageInfoPresenter.kt': 'cbb4a7bfa3e68fa1268e4240cd206e07dc90a59489b5029c343c27cfa505c585',
    SRC + 'widget/RadioButtonPickerFragment.java': 'c4b195783f60238653492b7aa0e41d1b9344ee67c684e61bdc38bb94c552a37e',
}


def body(data, signature, line):
    """Replace a single top-level Java method body in the pinned sources."""
    check(data.count(signature) == 1, signature)
    start = data.index(b' {\n', data.index(signature)) + 3
    end = data.index(b'\n    }', start)
    return data[:start] + b'        ' + line + data[end:]


def transform(frozen, before):
    for name, pin in INPUT.items():
        check(name in before and sha256(before[name]).hexdigest() == pin, name)
    check(all(key + b' = null;' in before[LIB] for key in (b'LIB_PIN', b'APP_PIN')),
          'disabled trust policy required')
    after = before.copy()
    for name, pin in STOCK.items():
        stock = (frozen / name).read_bytes()
        check(sha256(stock).hexdigest() == pin, name)
        after[name] = stock

    # Preserve the existing scope callback while restoring Lineage's process defaults.
    start = b'            boolean bindOverrideSysprops = '
    stop = b'            AppStateTracker ast = '
    donor = before[PROCESS]
    stock = after[PROCESS]
    for source in (donor, stock):
        check(source.count(start) == source.count(stop) == 1, PROCESS)
    after[PROCESS] = (donor[:donor.index(start)] + stock[stock.index(start):stock.index(stop)]
                      + donor[donor.index(stop):])

    # Remove donor-only controllers, SPA views, preference helpers and resources.
    for name in INPUT:
        if name.startswith(SETTINGS) and name not in STOCK:
            check(not (frozen / name).exists(), name)
            del after[name]
    after[STRINGS] = b'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="sandboxed_google_play">Google Play compatibility (experimental)</string>
</resources>
'''
    check(not any(b'AppManagePlayIntegrity' in data or b'app_play_integrity' in data
                  for name, data in after.items() if name.startswith(SETTINGS)), 'Settings UI')

    # Keep the local API spelling required by PackageManagerService and its tests.
    method = b'public boolean grantImplicitAccess('
    check(after[FILTER].count(method) == 1, FILTER)
    after[FILTER] = after[FILTER].replace(method, b'public boolean grantImplicitAccess2(')

    # No ordinary process gets a Play role, even via a direct static query in system_server.
    data = body(before[ENTRY], b'void maybeEnable(Context appCtx)', b'// Disabled host profile.')
    for sig in (b'boolean isEnabledFor(int packageId', b'boolean canBeEnabledFor(String pkgName)',
                b'boolean isEnabledFor(@NonNull String packageName, int userId, boolean'):
        data = body(data, sig, b'return false;')
    after[ENTRY] = data
    after[THREAD] = body(before[THREAD], b'static Service instantiateService(', b'return null;')

    # Retain SystemServer supplier signatures. Keep the parser's ordinary certificate
    # collection path and default PackageExt, with no client flag or source stamp scan.
    data = body(before[INIT], b'public void run()', b'// Keep PackageExtDefault.')
    after[INIT] = body(data, b'private int getExtFlags()', b'return 0;')
    after[HOOKS] = body(before[HOOKS], b'boolean shouldHideContentProvider(', b'return false;')
    data = body(before[REGISTRY], b'PackageParsingHooks getParsingHooks(',
                b'return PackageParsingHooks.DEFAULT;')
    after[REGISTRY] = body(data, b'PackageHooks getHooks(', b'return PackageHooks.DEFAULT;')
    after[CLIENT] = body(before[CLIENT], b'ParsedService maybeCreateClientService(', b'return null;')
    data = remove(before[PARSER], b'import android.ext.PackageId;\n')
    for indent, test in ((12, b'android.ext.PackageId.GMS_CORE_NAME'), (8, b'PackageId.GSF_NAME')):
        spaces = b' ' * indent
        start = data.index(b'\n\n' + spaces + b'if (' + test + b'.equals(pkg.getPackageName())) {')
        closing = b'\n' + spaces + b'}'
        end = data.index(closing, start) + len(closing)
        data = data[:start] + data[end:]
    after[PARSER] = data

    # No companion registration or Integrity state grant. Keep scopes intact.
    data = remove(before[STATE], b'import com.android.internal.gmscompat.GmsCompatApp;\n')
    for flag in (b'BLOCK_PLAY_INTEGRITY_API', b'PLAY_INTEGRITY_API_USED_AT_LEAST_ONCE',
                 b'SUPPRESS_PLAY_INTEGRITY_API_NOTIF'):
        data = remove(data, b'import static android.content.pm.GosPackageStateFlag.' + flag + b';\n')
    start = data.index(b'        @GosPackageStateFlag.Enum int[] playIntegrityFlags')
    data = data[:start] + data[data.index(b'        selfAccessPermission =', start):]
    start = data.index(b'        builder()\n                .readFlags(playIntegrityFlags)')
    data = data[:start] + data[data.index(b'        @GosPackageStateFlag.Enum int[] settings', start):]
    data = remove(data, b'                .readFlags(playIntegrityFlags)\n')
    data = remove(data, b'                .readWriteFlags(playIntegrityFlags)\n')
    after[STATE] = remove(data, b'                .readWriteFlag(PLAY_INTEGRITY_API_USED_AT_LEAST_ONCE)\n')
    return after


if __name__ == '__main__':
    run_stage(transform, __doc__)
