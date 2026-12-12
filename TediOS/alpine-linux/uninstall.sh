```sh
#!/bin/sh

# TediOS Update - Uninstaller
# Version: 1.0

set -e

INSTALL_DIR="/opt/tedios-update"
APP_FILE="/usr/share/applications/tedios-update.desktop"
LAUNCHER="/usr/local/bin/tedios-update"

echo "================================"
echo "       TEDIOS UPDATE"
echo "          UNINSTALL"
echo "================================"

# Check root permissions
if [ "$(id -u)" -ne 0 ]; then
    echo "Run this script as root:"
    echo "doas sh uninstall.sh"
    exit 1
fi

echo ""
echo "This will remove TediOS Update."
echo "Your TediOS system and personal files will remain untouched."
echo ""

printf "Continue? [y/N] "
read answer

case "$answer" in
    y|Y|yes|YES)
        ;;
    *)
        echo "Uninstallation cancelled."
        exit 0
        ;;
esac

echo ""
echo "Removing TediOS Update..."

# Remove application files
rm -rf "$INSTALL_DIR"

# Remove launcher
rm -f "$LAUNCHER"

# Remove desktop entry
rm -f "$APP_FILE"

echo ""
echo "TediOS Update was successfully removed."
echo "Your TediOS installation remains unchanged."
```
