#!/bin/sh
set -eu

src="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/dgxgb10tweak"
install -m 0755 "$src" /usr/local/sbin/dgxgb10tweak
echo "installed /usr/local/sbin/dgxgb10tweak"
