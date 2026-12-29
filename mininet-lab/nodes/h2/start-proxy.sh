#!/bin/sh
# Start the EST proxy in the foreground (run on h2).
HERE=$(cd "$(dirname "$0")" && pwd)
DATA="$HERE/data"
cd "$DATA" || { echo "Run setup-proxy.sh first."; exit 1; }
export EST_ADAPTER_CONFIG="$DATA/config.yaml"
# uvicorn directly, so the app (and its port-80 challenge server) starts only once.
VENV=$(cat "$HERE/venv-path")
exec "$VENV/bin/uvicorn" est_adapter.main:app \
    --host 0.0.0.0 --port 8443 \
    --ssl-certfile "$DATA/est.crt" --ssl-keyfile "$DATA/est.key"
