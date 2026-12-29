#!/bin/sh
# Prepare the EST proxy on h2 (every run; the CA must be running). Run install-proxy.sh once first.
# Gets the proxy's TLS certificate from step-ca and writes the proxy config into ./data.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LAB=$(cd "$HERE/../.." && pwd)
VENV=$(cat "$HERE/venv-path" 2>/dev/null)
DATA="$HERE/data"
ROOT="$LAB/nodes/h1/ca/step-ca/certs/root_ca.crt"
STEPCA="$LAB/nodes/h1/ca/step-ca"
EST_PASSWORD=labpass

[ -n "$VENV" ] && [ -x "$VENV/bin/python" ] || { echo "Run install-proxy.sh in WSL first."; exit 1; }
[ -f "$ROOT" ] || { echo "Run nodes/h1/ca/setup-step-ca.sh first."; exit 1; }

mkdir -p "$DATA"

# 2. TLS certificate for the proxy itself (IP 10.0.0.2). The CA must be running.
# It lasts 24 hours, so get a new one when missing or expiring within the hour.
if ! openssl x509 -in "$DATA/est.crt" -noout -checkend 3600 >/dev/null 2>&1; then
    "$LAB/bin/step" ca certificate 10.0.0.2 "$DATA/est.crt" "$DATA/est.key" \
        --ca-url https://10.0.0.1:9000 --root "$ROOT" \
        --provisioner admin --password-file "$STEPCA/password.txt" \
        --san 10.0.0.2 --force
fi

# 3. Proxy config: ACME to step-ca, one Basic-auth user "device".
HASH=$("$VENV/bin/python" -c "from est_adapter.auth.handler import hash_password_for_config as h; print(h('$EST_PASSWORD'))" 2>/dev/null)
cat > "$DATA/config.yaml" <<EOF
server:
  host: "0.0.0.0"
  port: 8443
  tls:
    cert_file: $DATA/est.crt
    key_file: $DATA/est.key
ca:
  mode: acme
  acme:
    directory_url: "https://10.0.0.1:9000/acme/acme/directory"
    account_email: "lab@example.com"
    account_storage_path: $DATA/acme_account
    ca_cert_file: $ROOT
    verify_tls: true
    challenge_port: 80
auth:
  method: basic
  basic:
    users:
      - username: device
        password_hash: "$HASH"
audit:
  log_file: $DATA/audit.log
admin:
  enabled: false
EOF
echo "Proxy ready. EST user: device / $EST_PASSWORD"
