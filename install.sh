#!/usr/bin/env bash
# =============================================================================
# ANAMOL FAST FILE SHARE — Universal POSIX Installer
# Termux (Android) | Kali / Ubuntu / Debian / Fedora / Arch / Alpine | macOS | WSL
#
#   curl -fsSL <raw-url>/install.sh | bash
#   bash install.sh
#
# Safe: no rm -rf of user/system paths, no hardcoded /sdcard or $PREFIX,
# no blind package-manager updates.
# =============================================================================
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-.}")" && pwd)"

# For `curl ... | bash`, fetch package files into a temp dir first
if [ ! -f "$DIR/bootstrap.py" ]; then
    BASE="${ANAMOL_BASE_URL:-https://raw.githubusercontent.com/Anamol-yadav7061/anamol-fast-fileshare/main}"
    DIR="$(mktemp -d)"
    for f in bootstrap.py pyproject.toml README.md LICENSE \
             anamol_fileshare/__init__.py anamol_fileshare/__main__.py \
             anamol_fileshare/cli.py anamol_fileshare/net.py \
             anamol_fileshare/platform_utils.py anamol_fileshare/server.py \
             anamol_fileshare/theme.py; do
        mkdir -p "$DIR/$(dirname "$f")"
        if command -v curl >/dev/null 2>&1; then
            curl -fsSL "$BASE/$f" -o "$DIR/$f"
        elif command -v wget >/dev/null 2>&1; then
            wget -qO "$DIR/$f" "$BASE/$f"
        else
            echo "❌ curl or wget required (or clone the repo and run bash install.sh)."
            exit 1
        fi
    done
fi

echo "⚡ ANAMOL FAST FILE SHARE — Cross-Platform Installer"
echo "🖥️  OS: $(uname -s) $(uname -m)"

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
    SUDO="sudo"
fi

install_optional() {
    if [ -n "${PREFIX:-}" ] && [[ "$PREFIX" == *com.termux* ]]; then
        echo "📱 Termux detected — installing Python + QR/helper tools..."
        pkg install -y python libqrencode termux-tools termux-api || true
        [ -d "$HOME/storage/shared" ] || termux-setup-storage || true
    elif command -v brew >/dev/null 2>&1; then
        echo "🍎 macOS / Homebrew detected — optional qrencode..."
        brew install qrencode || true
    elif command -v apt-get >/dev/null 2>&1; then
        echo "🐧 Debian/Ubuntu/Kali — optional qrencode..."
        $SUDO apt-get install -y qrencode || true
    elif command -v dnf >/dev/null 2>&1; then
        $SUDO dnf install -y qrencode || true
    elif command -v pacman >/dev/null 2>&1; then
        $SUDO pacman -Sy --noconfirm qrencode || true
    elif command -v apk >/dev/null 2>&1; then
        $SUDO apk add --no-cache qrencode || true
    elif command -v zypper >/dev/null 2>&1; then
        $SUDO zypper install -y qrencode || true
    else
        echo "ℹ️  No known package manager — pip qrcode fallback will be used."
    fi
}

if [[ " $* " != *" --minimal "* ]]; then
    install_optional
else
    echo "ℹ️  --minimal: skipping optional system tools."
fi

PYTHON="${PYTHON:-$(command -v python3 || command -v python || true)}"
if [ -z "$PYTHON" ]; then
    echo "❌ Python 3.9+ not found. Install Python and re-run."
    exit 1
fi

echo "🐍 Python: $($PYTHON --version)"
args=()
for arg in "$@"; do
    [ "$arg" = "--minimal" ] || args+=("$arg")
done
exec "$PYTHON" "$DIR/bootstrap.py" ${args[@]+"${args[@]}"}
