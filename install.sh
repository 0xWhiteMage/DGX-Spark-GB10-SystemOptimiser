#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
target=/usr/local/sbin/sparktuner
temporary=/usr/local/sbin/.sparktuner.install.$$
trap 'rm -f "$temporary"' EXIT HUP INT TERM
cp "$root/sparktuner" "$temporary"
chmod 0755 "$temporary"
mv -f "$temporary" "$target"
trap - EXIT HUP INT TERM
ln -sf sparktuner /usr/local/sbin/sparktweak
ln -sf sparktuner /usr/local/sbin/dgxgb10tweak
revision="$(git -C "$root" rev-parse HEAD 2>/dev/null || true)"
branch="$(git -C "$root" branch --show-current 2>/dev/null || true)"
if [ -n "$(git -C "$root" status --porcelain 2>/dev/null || true)" ]; then
  revision=""
fi
case "$revision" in
  *[!0-9a-f]*|"") revision="" ;;
esac
if [ -n "$revision" ]; then
  mkdir -p /var/lib/dgxgb10tweak
  python3 - "$revision" "$branch" <<'PY' > /var/lib/dgxgb10tweak/install.json.tmp
import json
import sys

print(json.dumps({"revision": sys.argv[1], "branch": sys.argv[2]}))
PY
  chmod 0600 /var/lib/dgxgb10tweak/install.json.tmp
  mv /var/lib/dgxgb10tweak/install.json.tmp /var/lib/dgxgb10tweak/install.json
else
  rm -f /var/lib/dgxgb10tweak/install.json
fi
echo "installed DGX Spark / GB10 System Optimiser as /usr/local/sbin/sparktuner"
echo "compatibility aliases: /usr/local/sbin/sparktweak and /usr/local/sbin/dgxgb10tweak"
echo "run: sudo sparktuner setup"
