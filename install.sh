#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
install -m 0755 "$root/sparktweak" /usr/local/sbin/sparktweak
ln -sf sparktweak /usr/local/sbin/dgxgb10tweak
echo "installed DGX Spark / GB10 System Tuner as /usr/local/sbin/sparktweak"
echo "compatibility alias: /usr/local/sbin/dgxgb10tweak"
echo "run: sudo sparktweak setup"
