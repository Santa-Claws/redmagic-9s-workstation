"""Compose a review-only in-memory candidate against the pinned ConnectivityService."""
from pathlib import Path


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("review anchor changed: " + old)
    return text.replace(old, new)


def candidate(src):
    src = once(src, 'updateLocalNetworkAddresses(null, nai.linkProperties);',
               'updateLocalNetworkAddresses(null, nai.linkProperties, nai);')
    src = once(src, 'updateLocalNetworkAddresses(newLp, oldLp);',
               'updateLocalNetworkAddresses(newLp, oldLp, nai);')
    src = once(src, '''     * @param oldLp old link properties
     */
    private void updateLocalNetworkAddresses(@Nullable final LinkProperties newLp,
            @NonNull final LinkProperties oldLp) {''', '''     * @param oldLp old link properties
     * @param changed network being updated or removed
     */
    private void updateLocalNetworkAddresses(@Nullable final LinkProperties newLp,
            @Nullable final LinkProperties oldLp, final NetworkAgentInfo changed) {''')
    src = once(src, 'removeLocalAddressesFromBpfMap(iface, MULTICAST_AND_BROADCAST_PREFIXES, oldLp);',
               'removeLocalAddressesFromBpfMap(iface, MULTICAST_AND_BROADCAST_PREFIXES);')
    src = once(src, '''                    new ArrayList<>(unicastLocalPrefixesToBeRemoved), linkProperty);
        }''', '''                    new ArrayList<>(unicastLocalPrefixesToBeRemoved));
        }
        removeObsoleteLocalDns(changed, oldLp, newLp);''')
    src = once(src, '''     * @param lp LinkProperties
     */
    private void removeLocalAddressesFromBpfMap(final String iface, final List<IpPrefix> prefixes,
                                                @Nullable final LinkProperties lp) {''', '''     */
    private void removeLocalAddressesFromBpfMap(final String iface, final List<IpPrefix> prefixes) {''')
    src = once(src, '''
            // Also remove the allow rule for dnses included in the prefix after removing the block
            // rule for prefix.
            removeLocalDnsesFromBpfMap(iface, prefix, lp);
''', '')
    start = src.index("    /**\n     * Removes DNS servers from local network access map")
    end = src.index("\n    }\n", start) + len("\n    }\n")
    return src[:start] + Path(__file__).with_name("DnsCleanup.java.in").read_text() + src[end:]
