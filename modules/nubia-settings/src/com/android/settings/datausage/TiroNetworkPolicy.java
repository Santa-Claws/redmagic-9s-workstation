// SPDX-License-Identifier: Apache-2.0
package com.android.settings.datausage;

import com.android.settings.R;

/** Describes the configured UID policy. The VPN client selects routes independently. */
final class TiroNetworkPolicy {
    private TiroNetworkPolicy() {}

    static int describe(boolean hasInternetPermission, boolean restrictAll,
            boolean restrictCellular, boolean restrictVpn, boolean restrictWifi) {
        if (!hasInternetPermission) return R.string.tiro_net_no_permission;
        if (restrictAll) return R.string.tiro_net_blocked;
        if (restrictWifi && restrictCellular) {
            return restrictVpn ? R.string.tiro_net_transports_off : R.string.tiro_net_require_vpn;
        }
        if (restrictVpn) return R.string.tiro_net_no_vpn;
        if (restrictWifi || restrictCellular) return R.string.tiro_net_custom;
        return R.string.tiro_net_default;
    }
}
