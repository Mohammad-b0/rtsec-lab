#!/bin/sh
# Start the facility CA in the foreground. Run on h1 (or anywhere, for a quick test).
HERE=$(cd "$(dirname "$0")" && pwd)
LAB=$(cd "$HERE/../../.." && pwd)
export STEPPATH="$HERE/step-ca"
# As root (Mininet) use h1's own hosts file, so device names lead to the proxy.
if [ "$(id -u)" = 0 ]; then
    set -- "$LAB/with-hosts.sh" "$LAB/nodes/h1/hosts"
else
    set --
fi
exec "$@" "$LAB/bin/step-ca" "$STEPPATH/config/ca.json" --password-file "$STEPPATH/password.txt"
