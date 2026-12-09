#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
install -m 0755 "$root/sparktuner" /usr/local/sbin/sparktuner
ln -sf sparktuner /usr/local/sbin/sparktweak
ln -sf sparktuner /usr/local/sbin/dgxgb10tweak
echo "installed DGX Spark / GB10 System Optimiser as /usr/local/sbin/sparktuner"
echo "compatibility aliases: /usr/local/sbin/sparktweak and /usr/local/sbin/dgxgb10tweak"
echo "run: sudo sparktuner setup"
