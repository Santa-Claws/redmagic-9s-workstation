// SPDX-License-Identifier: Apache-2.0
package org.redmagicworkstation.servicepair.wire;

// Integer test sentinel only. Exposes no Binder definition.
interface ILookup {
    int lookup(String packageName, int processState, String interfaceName);
}
