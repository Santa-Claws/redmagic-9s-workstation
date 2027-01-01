# SPDX-License-Identifier: Apache-2.0
"""Narrow source transform for the disabled Owner receipt check."""
from hashlib import sha256


def extend(admission: str) -> str:
    if sha256(admission.encode()).hexdigest() != "42e406dca55459bdd637ef29312758c42b58d8563a5819516fa0cce77267b784":
        raise ValueError("review the changed admission check")
    start = admission.index("        var p = pm.getProviderInfo(")
    end = admission.index("        return p != null", start)
    return admission[:start] + """        // Verify the Owner UID before supplying it as the visibility filter. Keep
        // the original Binder identity and the same package manager snapshot.
        if (!capture.stillMatches(app)) return false;
        final int checkedUid = app.uid;
        var component = pm.getProviderInfo(new ComponentName(CORE, ROUTER), 0L, UserHandle.USER_SYSTEM);
        if (!matches(component, app, capture, state, updated)) return false;
        var authority = pm.resolveContentProvider(AUTHORITY, 0L, UserHandle.USER_SYSTEM, checkedUid);
        return matches(authority, app, capture, state, updated);
    }

    private static boolean matches(ProviderInfo p, ApplicationInfo app, OwnerPackages capture,
            PackageState state, long updated) {
""" + admission[end:]
