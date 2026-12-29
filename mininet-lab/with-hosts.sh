#!/bin/sh
# Run a command with its own private /etc/hosts.
# Usage: with-hosts.sh HOSTS_FILE command [args...]
# Needs root (Mininet hosts are root). Other processes keep the normal /etc/hosts.
HOSTS=$(realpath "$1")
shift
exec unshare -m sh -c 'mount --bind "$0" /etc/hosts && exec "$@"' "$HOSTS" "$@"
