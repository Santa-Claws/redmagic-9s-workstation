package org.redmagicworkstation.fixture;

// Only synthetic package claims cross the wire. The gate derives identity from Binder.
interface IGate {
    void client(String expected);
    void restricted(@nullable String expected);
    void eligibility(boolean allowed);
    int accepted();
}
