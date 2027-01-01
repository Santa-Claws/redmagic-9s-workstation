// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.servicepair.wire;

// Integer test sentinel only. Never returns configuration or a capability.
interface IStart {
    int connect(String packageName, String processName, IBinder processBinder);
}
