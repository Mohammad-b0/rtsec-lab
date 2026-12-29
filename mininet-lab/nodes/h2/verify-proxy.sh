#!/bin/sh
# Check the EST proxy from another host. Usage: verify-proxy.sh [proxy-ip]
IP=${1:-10.0.0.2}
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT="$HERE/../h1/ca/step-ca/certs/root_ca.crt"
URL="https://$IP:8443/.well-known/est"

echo "1. /cacerts with the root trusted"
for i in 1 2 3 4 5 6 7 8 9 10; do
    code=$(curl -s -o /dev/null -w '%{http_code}' --cacert "$ROOT" "$URL/cacerts") && [ "$code" = 200 ] && break
    sleep 1
done
echo "   HTTP $code (expect 200)"
[ "$code" = 200 ] || exit 1

echo "2. simpleenroll without a password"
code=$(curl -s -o /dev/null -w '%{http_code}' --cacert "$ROOT" -X POST \
    -H 'Content-Type: application/pkcs10' "$URL/simpleenroll")
echo "   HTTP $code (expect 401)"
