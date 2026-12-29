#!/bin/sh
# Check the running CA from the outside, the way any other host would.
# Usage: verify-step-ca.sh [CA_HOST]   (default 10.0.0.1)
set -eu

HOST=${1:-10.0.0.1}
HERE=$(cd "$(dirname "$0")" && pwd)
LAB=$(cd "$HERE/../../.." && pwd)
STEP="$LAB/bin/step"
ROOT="$HERE/step-ca/certs/root_ca.crt"
URL="https://$HOST:9000"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "1. Health (TLS verified against the root certificate)"
for i in 1 2 3 4 5 6 7 8 9 10; do
    "$STEP" ca health --ca-url "$URL" --root "$ROOT" 2>/dev/null && break
    [ "$i" = 10 ] && { echo "CA not answering at $URL"; exit 1; }
    sleep 1
done

echo "2. Root fingerprint offered by the CA matches the file"
"$STEP" certificate fingerprint "$ROOT"
curl -fsS --cacert "$ROOT" "$URL/roots.pem" | "$STEP" certificate fingerprint /dev/stdin

echo "3. ACME directory is published"
curl -fsS --cacert "$ROOT" "$URL/acme/acme/directory"
echo

echo "4. Without the root, the CA is not trusted (this must fail)"
if curl -fsS "$URL/health" >/dev/null 2>&1; then
    echo "FAIL: CA was trusted without the root"; exit 1
fi
echo "refused, as expected"

echo "5. The CA can sign a certificate and the chain verifies"
"$STEP" ca certificate test.lab "$TMP/t.crt" "$TMP/t.key" \
    --ca-url "$URL" --root "$ROOT" --provisioner admin \
    --password-file "$HERE/step-ca/password.txt" --san 10.0.0.9
cat "$ROOT" > "$TMP/roots.pem"
openssl verify -CAfile "$TMP/roots.pem" -untrusted "$TMP/t.crt" "$TMP/t.crt"
openssl x509 -in "$TMP/t.crt" -noout -subject -issuer -ext subjectAltName

echo "All CA checks passed."
