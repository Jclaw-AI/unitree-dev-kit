#!/usr/bin/env bash
# Clone the official Unitree SDK repositories into third_party/ (gitignored) and
# install unitree_sdk2py into the current Python environment.
#
# The SDKs are BSD-3-Clause licensed by Unitree Robotics. This project does not
# redistribute them; this script only fetches them from the official GitHub.
#
# Usage: scripts/bootstrap_unitree_sdk.sh [--with-mujoco] [--no-install]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/third_party"
WITH_MUJOCO=0
INSTALL=1
for arg in "$@"; do
  case "$arg" in
    --with-mujoco) WITH_MUJOCO=1 ;;
    --no-install) INSTALL=0 ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

repos=(unitree_sdk2_python unitree_sdk2)
if [ "$WITH_MUJOCO" = 1 ]; then repos+=(unitree_mujoco); fi

mkdir -p "$DEST"
for repo in "${repos[@]}"; do
  if [ -d "$DEST/$repo/.git" ]; then
    echo "update: $repo"
    git -C "$DEST/$repo" pull --ff-only
  else
    echo "clone:  $repo"
    git clone --depth 1 "https://github.com/unitreerobotics/$repo.git" "$DEST/$repo"
  fi
done

if [ "$INSTALL" = 1 ]; then
  echo "install: unitree_sdk2py (editable) into $(command -v python3)"
  python3 -m pip install -e "$DEST/unitree_sdk2_python"
fi

cat <<'MSG'

Done. Next:
  udk doctor --backend sdk --iface <your-wired-interface>
unitree_sdk2py needs CycloneDDS 0.10.x. If the install failed, see docs/sdk-setup.md.
MSG
