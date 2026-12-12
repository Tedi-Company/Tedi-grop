#!/bin/sh

# TediOS Update - Enable Updates
# Version: 1.0

set -e

INSTALL_DIR="/opt/tedios-update"
APP_DIR="/usr/share/applications"
BIN_DIR="/usr/local/bin"
SERVICE_DIR="/etc/local.d"

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
UPDATE_DIR="$SCRIPT_DIR/TediOS-Update"

echo "================================"
echo "       TEDIOS UPDATE"
echo "================================"

# Check root permissions
if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script as root:"
    echo "doas sh enable-updates.sh"
    exit 1
fi

# Check XFCE
if ! command -v xfce4-session >/dev/null 2>&1; then
    echo "Error: XFCE4 was not found."
    exit 1
fi

# Check Python
if ! command -v python3 >/dev/null 2>&1; then
    echo "Installing Python..."
    apk add python3
fi

# Install dependencies
echo "Installing dependencies..."
apk add py3-gobject3 gtk+3.0 curl

# Check application files
if [ ! -f "$UPDATE_DIR/main.py" ]; then
    echo "Error: main.py not found in $UPDATE_DIR"
    exit 1
fi

if [ ! -f "$SCRIPT_DIR/updater.sh" ]; then
    echo "Error: updater.sh not found."
    exit 1
fi

# Create directories
mkdir -p "$INSTALL_DIR"
mkdir -p "$APP_DIR"
mkdir -p "$BIN_DIR"

# Install application
cp -R "$UPDATE_DIR/." "$INSTALL_DIR/"
cp "$SCRIPT_DIR/updater.sh" "$INSTALL_DIR/updater.sh"

chmod +x "$INSTALL_DIR/updater.sh"

# Create launcher
cat > "$BIN_DIR/tedios-update" <<'EOF'
#!/bin/sh
exec python3 /opt/tedios-update/main.py "$@"
EOF

chmod +x "$BIN_DIR/tedios-update"

# Create desktop entry
cat > "$APP_DIR/tedios-update.desktop" <<'EOF'
[Desktop Entry]
Version=1.0
Type=Application
Name=TediOS Update
Comment=Manage TediOS and Alpine Linux updates
Exec=tedios-update
Icon=system-software-update
Terminal=false
Categories=System;Settings;
StartupNotify=true
EOF

chmod 644 "$APP_DIR/tedios-update.desktop"

echo ""
echo "TediOS Update was successfully enabled!"
echo "You can open it from the XFCE applications menu."
echo ""
echo "Command: tedios-update"
