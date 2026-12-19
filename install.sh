#!/bin/sh
set -eu

root="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
system="$(uname -s 2>/dev/null || printf Linux)"
if [ "$system" = Darwin ]; then
  bindir=/usr/local/bin
  state_dir=/var/db/systemoptimiser
else
  bindir=/usr/local/sbin
  state_dir=/var/lib/dgxgb10tweak
fi
user_bindir=/usr/local/bin
if [ "$system" = Darwin ] || [ "$bindir" != /usr/local/sbin ]; then
  user_bindir="$bindir"
fi
target="$bindir/systemoptimiser"
prepare_state_dir() {
  python3 - "$1" ${2:+"$2"} <<'STATE_DIR_EOF'
import os
import stat
import sys

path = sys.argv[1]
create = len(sys.argv) < 3 or sys.argv[2] == "create"
try:
    if create:
        os.makedirs(path, exist_ok=True)
    stat_result = os.lstat(path)
    if not stat.S_ISDIR(stat_result.st_mode):
        raise SystemExit(f"state path {path} is not a real directory")
    if stat_result.st_uid != 0:
        raise SystemExit(f"state directory {path} is not root-owned")
    if stat_result.st_mode & 0o022:
        os.chmod(path, 0o711)
        stat_result = os.lstat(path)
    if stat_result.st_mode & 0o022:
        raise SystemExit(f"state directory {path} remains group/world-writable")
except OSError as exc:
    raise SystemExit(f"could not prepare state directory {path}: {exc}") from exc
STATE_DIR_EOF
}
if ! command -v python3 >/dev/null 2>&1; then
  echo "error: python3 is required before installing systemoptimiser" >&2
  exit 1
fi
if ! python3 -c 'import sys; raise SystemExit(sys.version_info < (3, 9))' 2>/dev/null; then
  echo "error: Python 3.9 or newer is required before installing systemoptimiser" >&2
  exit 1
fi
if [ ! -d "$bindir" ]; then
  mkdir -p "$bindir" 2>/dev/null || true
fi
if [ ! -w "$bindir" ]; then
  echo "error: $bindir is not writable; rerun the installer with sudo" >&2
  exit 1
fi
existing_project_alias() {
  path="$1"
  if [ -L "$path" ]; then
    resolved="$(python3 - "$path" <<'RESOLVE_EOF'
import os
import sys

print(os.path.realpath(sys.argv[1]))
RESOLVE_EOF
)"
    [ -n "$resolved" ] && [ -f "$resolved" ] && grep -q 'System Optimiser' "$resolved" 2>/dev/null
    return
  fi
  [ -f "$path" ] && grep -q 'System Optimiser' "$path" 2>/dev/null
}

python3 - "$root/sparktuner" <<'COMPILE_EOF'
import pathlib
import sys

compile(pathlib.Path(sys.argv[1]).read_bytes(), sys.argv[1], "exec")
COMPILE_EOF
temporary="$(mktemp "$bindir/.sparktuner.install.XXXXXX")"
trap 'rm -f "$temporary"' EXIT HUP INT TERM
cp "$root/sparktuner" "$temporary"
chmod 0755 "$temporary"
python3 - "$temporary" <<'FSYNC_EOF'
import os
import sys

with open(sys.argv[1], "rb") as handle:
    os.fsync(handle.fileno())
FSYNC_EOF
if { [ -e "$target" ] || [ -L "$target" ]; } && ! existing_project_alias "$target"; then
  echo "error: $target already exists and does not look like this project; refusing to overwrite an unrelated executable" >&2
  exit 1
fi
mv -f "$temporary" "$target"
python3 - "$bindir" <<'FSYNC_DIR_EOF'
import os
import sys

fd = os.open(sys.argv[1], os.O_RDONLY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
FSYNC_DIR_EOF
trap - EXIT HUP INT TERM
for alias_name in aituner sparktuner sparktweak dgxgb10tweak; do
  if alias_tmp="$(mktemp "$bindir/.sparktuner-alias.XXXXXX")"; then
    trap 'rm -f "$alias_tmp"' EXIT HUP INT TERM
    rm -f "$alias_tmp"
    alias_path="$bindir/$alias_name"
    if ! ln -s systemoptimiser "$alias_tmp"; then
      rm -f "$alias_tmp"
      echo "warning: could not install optional compatibility alias $alias_name" >&2
    elif { [ -e "$alias_path" ] || [ -L "$alias_path" ]; } && ! existing_project_alias "$alias_path"; then
      rm -f "$alias_tmp"
      echo "warning: $alias_path already exists; optional compatibility alias not replaced" >&2
    elif ! mv -f "$alias_tmp" "$alias_path"; then
      rm -f "$alias_tmp"
      echo "warning: could not install optional compatibility alias $alias_name" >&2
    fi
    trap - EXIT HUP INT TERM
  else
    echo "warning: could not install optional compatibility alias $alias_name" >&2
  fi
done
if [ "$user_bindir" != "$bindir" ]; then
  if [ ! -d "$user_bindir" ]; then
    mkdir -p "$user_bindir" 2>/dev/null || true
  fi
  user_link="$user_bindir/systemoptimiser"
  if [ ! -w "$user_bindir" ]; then
    echo "warning: $user_bindir is not writable; systemoptimiser may only be in root shell paths" >&2
  elif link_tmp="$(mktemp "$user_bindir/.systemoptimiser-link.XXXXXX")"; then
    trap 'rm -f "$link_tmp"' EXIT HUP INT TERM
    rm -f "$link_tmp"
    if ! ln -s "$target" "$link_tmp"; then
      rm -f "$link_tmp"
      echo "warning: could not install user-path command $user_link" >&2
    elif { [ -e "$user_link" ] || [ -L "$user_link" ]; } && ! existing_project_alias "$user_link"; then
      rm -f "$link_tmp"
      echo "warning: $user_link already exists; user-path command not replaced" >&2
    elif ! mv -f "$link_tmp" "$user_link"; then
      rm -f "$link_tmp"
      echo "warning: could not install user-path command $user_link" >&2
    fi
    trap - EXIT HUP INT TERM
  else
    echo "warning: could not install user-path command $user_link" >&2
  fi
fi
python3 - "$bindir" <<'FSYNC_ALIAS_DIR_EOF'
import os
import sys

fd = os.open(sys.argv[1], os.O_RDONLY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
FSYNC_ALIAS_DIR_EOF
if [ "$user_bindir" != "$bindir" ] && [ -d "$user_bindir" ]; then
python3 - "$user_bindir" <<'FSYNC_USER_DIR_EOF'
import os
import sys

fd = os.open(sys.argv[1], os.O_RDONLY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
FSYNC_USER_DIR_EOF
fi
if ! command -v git >/dev/null 2>&1; then
  revision=""
  branch=""
  echo "warning: git is unavailable; update provenance metadata will not be recorded" >&2
elif [ ! -d "$root/.git" ] && [ ! -f "$root/.git" ]; then
  revision=""
  branch=""
else
  owner_probe="$(python3 - "$root" <<'OWNER_EOF'
import os
import pwd
import sys

try:
    stat_result = os.stat(sys.argv[1])
    print(f"{stat_result.st_uid}:{pwd.getpwuid(stat_result.st_uid).pw_name}")
except (OSError, KeyError):
    print("")
OWNER_EOF
)"
  owner_uid="${owner_probe%%:*}"
  owner_user="${owner_probe#*:}"
  current_uid="$(id -u 2>/dev/null || printf 0)"
  use_owner_git=0
  provenance_unsafe=0
  if [ -z "$owner_uid" ]; then
    provenance_unsafe=1
  elif [ "$owner_uid" != "$current_uid" ]; then
    if [ "$current_uid" = 0 ] && [ "$owner_uid" != 0 ] && [ -n "$owner_user" ] && command -v sudo >/dev/null 2>&1; then
      use_owner_git=1
    else
      provenance_unsafe=1
    fi
  elif [ "$current_uid" = 0 ]; then
    provenance_unsafe=1
  fi
  provenance_git() {
    if [ "$use_owner_git" = 1 ]; then
      sudo -n -H -u "$owner_user" env -i PATH="$PATH" GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null git -C "$root" "$@"
    else
      env -i PATH="$PATH" GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null git -C "$root" "$@"
    fi
  }
  if [ "$provenance_unsafe" = 1 ]; then
    revision=""
    branch=""
    echo "warning: checkout ownership is not safely unprivileged; git provenance skipped rather than running repository-controlled Git commands with unnecessary privilege" >&2
  else
    revision="$(provenance_git rev-parse HEAD 2>/dev/null || true)"
    branch="$(provenance_git branch --show-current 2>/dev/null || true)"
    if [ -n "$(provenance_git status --porcelain 2>/dev/null || true)" ]; then
      revision=""
    fi
  fi
fi
case "$revision" in
  *[!0-9a-f]*|"") revision="" ;;
esac
if [ -n "$revision" ]; then
  if prepare_state_dir "$state_dir" 2>/dev/null && [ -w "$state_dir" ]; then
    metadata_tmp="$(mktemp "$state_dir/.install.json.XXXXXX")"
    trap 'rm -f "$metadata_tmp"' EXIT HUP INT TERM
    python3 - "$revision" "$branch" "$metadata_tmp" <<'PY'
import json
import os
import sys

with open(sys.argv[3], "w", encoding="utf-8") as handle:
    handle.write(json.dumps({"revision": sys.argv[1], "branch": sys.argv[2]}) + "\n")
    handle.flush()
    os.fchmod(handle.fileno(), 0o600)
    os.fsync(handle.fileno())
PY
    mv "$metadata_tmp" "$state_dir/install.json"
    python3 - "$state_dir" <<'FSYNC_STATE_EOF'
import os
import sys

fd = os.open(sys.argv[1], os.O_RDONLY)
try:
    os.fsync(fd)
finally:
    os.close(fd)
FSYNC_STATE_EOF
    trap - EXIT HUP INT TERM
  else
    echo "warning: $state_dir is not writable; update provenance metadata was not recorded" >&2
  fi
else
  if prepare_state_dir "$state_dir" inspect 2>/dev/null; then
    rm -f "$state_dir/install.json" 2>/dev/null || true
  fi
  echo "warning: clean git provenance was unavailable; future update checks may fall back to file comparison" >&2
fi
echo "installed Local AI System Optimiser as $target"
echo "compatibility aliases: $bindir/aituner, $bindir/sparktuner, $bindir/sparktweak, and $bindir/dgxgb10tweak"
echo "first inspect: systemoptimiser doctor"
echo "preview plan: systemoptimiser setup --dry-run --yes"
echo "then apply interactively: sudo systemoptimiser setup"
