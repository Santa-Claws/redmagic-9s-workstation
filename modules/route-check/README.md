# Tiro Route Check

Disposable foreground probe for LineageOS per-app controls. Build with an API 36 Android jar, JDK 17+, Android build tools on PATH and zip. Run `ANDROID_JAR=/absolute/path/android.jar ./build.sh`. The resulting `out/RouteCheck.apk` uses a throwaway signer. Verify the selected device and package absence before installing. Each rebuild needs a clean install.

Tap **Run once** to sample the default network and try TCP port 443 on Cloudflare's public IPv4 and IPv6 DNS addresses, Android name resolution for example.com and a temporary listener on IPv4 loopback. Remote endpoints can see the connecting address. No HTTP or application data is sent. DNS may be cached. A successful TCP connection alone cannot identify the exit route.

Record the initial app policy, force-stop and reopen between runs, and wait for all pending labels to settle. Restore the policy and repeat the baseline before removing org.redmagicworkstation.routecheck. See [test results](../../docs/development/app-routing.md). No root or VPN service required.
