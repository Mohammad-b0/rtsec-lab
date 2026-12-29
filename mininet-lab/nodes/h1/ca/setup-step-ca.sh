#!/bin/sh
# One-time setup of the facility CA (step-ca) for host h1.
# Downloads the step and step-ca binaries and creates a new CA with an ACME
# provisioner. Safe to re-run: it does nothing if the CA already exists.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
LAB=$(cd "$HERE/../../.." && pwd)
BIN="$LAB/bin"
export STEPPATH="$HERE/step-ca"

CA_VERSION=0.31.0
CLI_VERSION=0.31.1
BASE=https://github.com/smallstep

mkdir -p "$BIN"

if [ ! -x "$BIN/step-ca" ]; then
    echo "Downloading step-ca $CA_VERSION"
    curl -fsSL "$BASE/certificates/releases/download/v$CA_VERSION/step-ca_linux_amd64.tar.gz" |
        tar -xz -C "$BIN" --strip-components=1 step-ca_linux_amd64/step-ca
fi

if [ ! -x "$BIN/step" ]; then
    echo "Downloading step $CLI_VERSION"
    curl -fsSL "$BASE/cli/releases/download/v$CLI_VERSION/step_linux_amd64.tar.gz" |
        tar -xz -C "$BIN" --strip-components=2 step_linux_amd64/bin/step
fi

if [ -f "$STEPPATH/config/ca.json" ]; then
    echo "CA already exists in $STEPPATH"
    exit 0
fi

mkdir -p "$STEPPATH"
echo "mininet-lab" > "$STEPPATH/password.txt"

# The CA certificate must be valid for the names clients use to reach it.
"$BIN/step" ca init \
    --name "RTsec Lab Facility CA" \
    --dns 10.0.0.1 --dns localhost \
    --address ":9000" \
    --provisioner admin \
    --password-file "$STEPPATH/password.txt" \
    --provisioner-password-file "$STEPPATH/password.txt" \
    --acme

echo "CA created. Root certificate: $STEPPATH/certs/root_ca.crt"
