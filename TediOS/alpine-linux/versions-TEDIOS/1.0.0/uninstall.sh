#!/bin/sh

# TediOS 1.0.0 - Uninstaller
# Tedi Company

set -eu

TEDIOS_VERSION="1.0.0"

PROFILE_MARKER="# TEDIOS_AUTO_START_XFCE"
UPDATE_DIR="/opt/tedios-update"

if [ "$(id -u)" -ne 0 ]; then
    echo "Execute este script como root."
    exit 1
fi

if [ ! -f /etc/alpine-release ]; then
    echo "Este desinstalador foi feito para Alpine Linux."
    exit 1
fi

echo "======================================"
echo "       TediOS 1.0.0 - Uninstaller"
echo "======================================"
echo
echo "Serão removidos:"
echo "- XFCE4"
echo "- Xorg e Xinit"
echo "- NetworkManager"
echo "- Configurações de inicialização do TediOS"
echo "- Aplicativo TediOS Update"
echo
echo "Serão mantidos:"
echo "- Flatpak"
echo "- ONLYOFFICE"
echo "- Firefox"
echo "- Ferramentas de áudio"
echo "- Alpine Linux"
echo

printf "Deseja continuar? [y/N]: "
read answer

case "$answer" in
    y|Y|yes|YES) ;;
    *)
        echo "Operação cancelada."
        exit 0
        ;;
esac

echo
echo "Removendo configurações do TediOS..."

# Remove somente o bloco de inicialização identificado
# pelo marcador do TediOS no perfil dos usuários.
for profile in /home/*/.profile; do
    [ -f "$profile" ] || continue

    tmp="${profile}.tedios-tmp"

    awk -v marker="$PROFILE_MARKER" '
        index($0, marker) { skip=1; next }
        skip && /^$/ { next }
        skip && /TEDIOS_AUTO_START_XFCE/ { next }
        skip { skip=0 }
        { print }
    ' "$profile" > "$tmp"

    cat "$tmp" > "$profile"
    rm -f "$tmp"
done

# Remove .xinitrc somente quando contém a configuração
# específica criada pelo instalador do TediOS.
for xinitrc in /home/*/.xinitrc; do
    [ -f "$xinitrc" ] || continue

    if grep -q 'dbus-run-session startxfce4' "$xinitrc"; then
        rm -f "$xinitrc"
    fi
done

# Para serviços instalados pelo TediOS.
rc-update del networkmanager default 2>/dev/null || true
rc-service networkmanager stop 2>/dev/null || true

echo
echo "Removendo componentes do ambiente gráfico..."

# Não remover dependências automaticamente.
# Isso evita apagar bibliotecas compartilhadas necessárias
# a outros programas.
apk del \
    xfce4 \
    xfce4-terminal \
    xfce4-screensaver \
    xfce4-power-manager \
    xfce4-notifyd \
    xfce4-pulseaudio-plugin \
    xorg-server \
    xinit \
    xf86-input-libinput \
    networkmanager \
    networkmanager-cli \
    networkmanager-tui \
    2>/dev/null || true

echo
echo "Removendo aplicativo TediOS Update..."

rm -rf "$UPDATE_DIR"
rm -f /usr/local/bin/tedios-update
rm -f /usr/share/applications/tedios-update.desktop

# Remove o estado da versão inicial.
rm -f /etc/tedios/version.json

echo
echo "======================================"
echo " TediOS 1.0.0 desinstalado."
echo "======================================"
echo
echo "Flatpak, ONLYOFFICE, Firefox e ferramentas"
echo "de áudio foram preservados."
echo
echo "Reinicie o sistema para concluir."
