#!/bin/sh
# Get a certificate for a device name from the EST proxy.
# Usage: enroll-device.sh NAME OUTDIR     e.g. enroll-device.sh tdwii-scp.lab /tmp/h4-certs
[ $# = 2 ] || { echo "Usage: $0 NAME OUTDIR"; exit 1; }
HERE=$(cd "$(dirname "$0")" && pwd)
"$(cat "$HERE/venv-path")/bin/python" -W ignore "$HERE/enroll-device.py" "$1" "$2"
openssl x509 -in "$2/$1.crt" -noout -subject -issuer -dates -ext subjectAltName
