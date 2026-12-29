#!/bin/sh
# One-time install of the EST proxy's Python environment. Run in plain WSL (needs internet;
# Mininet hosts have none).
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
VENV="$HOME/.venvs/est-proxy"

# uv, because the WSL Ubuntu has no python3-venv.
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
if [ ! -x "$VENV/bin/python" ]; then
    uv venv "$VENV"
    uv pip install --python "$VENV/bin/python" -e "$HERE/certificate-orchestrator-proxy"
    # oscrypto 1.3.0 fails on OpenSSL 3.0.13; the git version works.
    uv pip install --python "$VENV/bin/python" "oscrypto @ git+https://github.com/wbond/oscrypto.git@master"
fi
echo "$VENV" > "$HERE/venv-path"   # Mininet hosts run as root, whose $HOME differs
echo "Python environment ready: $VENV"
