#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
target=/usr/local/sbin/aituner
if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required before installing aituner" >&2
  exit 1
fi
if [ ! -w /usr/local/sbin ]; then
  echo "error: /usr/local/sbin is not writable; rerun the installer with sudo" >&2
  exit 1
fi
python3 - "$root/sparktuner" <<'COMPILE_EOF'
import pathlib
import sys

compile(pathlib.Path(sys.argv[1]).read_bytes(), sys.argv[1], "exec")
COMPILE_EOF
temporary="$(mktemp /usr/local/sbin/.sparktuner.install.XXXXXX)"
trap 'rm -f "$temporary"' EXIT HUP INT TERM
cp "$root/sparktuner" "$temporary"
chmod 0755 "$temporary"
python3 - "$temporary" <<'FSYNC_EOF'
import os
import sys

with open(sys.argv[1], "rb") as handle:
    os.fsync(handle.fileno())
FSYNC_EOF
mv -f "$temporary" "$target"
trap - EXIT HUP INT TERM
for alias_name in sparktuner sparktweak dgxgb10tweak; do
  if alias_tmp="$(mktemp /usr/local/sbin/.sparktuner-alias.XXXXXX)"; then
    rm -f "$alias_tmp"
    if ! ln -s aituner "$alias_tmp" || ! mv -T "$alias_tmp" "/usr/local/sbin/$alias_name"; then
      rm -f "$alias_tmp"
      echo "warning: could not install optional compatibility alias $alias_name" >&2
    fi
  else
    echo "warning: could not install optional compatibility alias $alias_name" >&2
  fi
done
if command -v git >/dev/null 2>&1; then
  revision="$(git -c safe.directory="$root" -C "$root" rev-parse HEAD 2>/dev/null || true)"
  branch="$(git -c safe.directory="$root" -C "$root" branch --show-current 2>/dev/null || true)"
  if [ -n "$(git -c safe.directory="$root" -C "$root" status --porcelain 2>/dev/null || true)" ]; then
    revision=""
  fi
else
  revision=""
  branch=""
  echo "warning: git is unavailable; update provenance metadata will not be recorded" >&2
fi
case "$revision" in
  *[!0-9a-f]*|"") revision="" ;;
esac
if [ -n "$revision" ]; then
  mkdir -p /var/lib/dgxgb10tweak
  metadata_tmp="$(mktemp /var/lib/dgxgb10tweak/.install.json.XXXXXX)"
  trap 'rm -f "$metadata_tmp"' EXIT HUP INT TERM
  python3 - "$revision" "$branch" "$metadata_tmp" <<'PY'
import json
import os
import sys

with open(sys.argv[3], "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"revision": sys.argv[1], "branch": sys.argv[2]}) + "\n")
    handle.flush()
    os.fsync(handle.fileno())
PY
  chmod 0600 "$metadata_tmp"
  mv "$metadata_tmp" /var/lib/dgxgb10tweak/install.json
  trap - EXIT HUP INT TERM
else
  rm -f /var/lib/dgxgb10tweak/install.json
  echo "warning: clean git provenance was unavailable; future update checks may fall back to file comparison" >&2
fi
echo "installed Local AI System Optimiser as /usr/local/sbin/aituner"
echo "compatibility aliases: /usr/local/sbin/sparktuner, /usr/local/sbin/sparktweak, and /usr/local/sbin/dgxgb10tweak"
echo "run: sudo aituner setup"
