#!/usr/bin/env bash
# macfm uninstaller -- macOS and Linux
# Usage: bash uninstall.sh
set -eu
[[ -n "${BASH_VERSION:-}" ]] && set -o pipefail

INSTALL_DIR="$HOME/.local/share/macfm"
LAUNCHER="$HOME/.local/bin/macfm"
DESKTOP_FILE="$HOME/.local/share/applications/macfm.desktop"

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
info()  { echo -e "${GREEN}[macfm]${NC} $*"; }
warn()  { echo -e "${YELLOW}[macfm]${NC} $*"; }
error() { echo -e "${RED}[macfm] ERROR:${NC} $*" >&2; exit 1; }

[[ -d "$INSTALL_DIR" ]] || error "macfm does not appear to be installed (expected $INSTALL_DIR)."

read -r -p "Remove macfm from $INSTALL_DIR? [y/N] " confirm
case "$confirm" in
  [yY]|[yY][eE][sS]) ;;
  *) echo "Aborted."; exit 0 ;;
esac

rm -rf "$INSTALL_DIR"
info "Removed $INSTALL_DIR"

[[ -f "$LAUNCHER" ]] && { rm -f "$LAUNCHER"; info "Removed $LAUNCHER"; }

if [[ "$(uname -s)" == "Darwin" && -d "/Applications/macfm.app" ]]; then
  rm -rf "/Applications/macfm.app"
  info "Removed /Applications/macfm.app"
fi
[[ -f "$DESKTOP_FILE" ]] && {
  rm -f "$DESKTOP_FILE"
  info "Removed $DESKTOP_FILE"
  command -v update-desktop-database &>/dev/null && \
    update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
}

echo ""
info "macfm uninstalled."
