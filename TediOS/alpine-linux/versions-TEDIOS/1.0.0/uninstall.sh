#!/bin/sh

# TediOS 1.0.0 - Uninstaller
# Tedi Company
# Alpine Linux

set -eu

TEDIOS_VERSION="1.0.0"
PROFILE_MARKER="# TEDIOS_AUTO_START_XFCE"

UPDATE_DIR="/opt/tedios-update"
VERSION_FILE="/etc/tedios/version.json"

# --------------------------------------------------
# 1. VERIFICAÇÕES
# --------------------------------------------------

if [ "$(id -u)" -ne 0 ]; then
    echo "[ERRO] Execute este script como root."
    exit 1
fi

if [ ! -f /etc/alpine-release ]; then
    echo "[ERRO] Este desinstalador foi feito para Alpine Linux."
    exit 1
fi

if [ ! -f "$VERSION_FILE" ]; then
    echo "[ERRO] Instalação do TediOS não encontrada."
    exit 1
fi

if ! grep -q "\"version\"[[:space:]]*:[[:space:]]*\"$TEDIOS_VERSION\"" "$VERSION_FILE"; then
    echo "[ERRO] A versão instalada não corresponde à $TEDIOS_VERSION."
    exit 1
fi

# --------------------------------------------------
# 2. CONFIRMAÇÃO
# --------------------------------------------------

echo "======================================"
echo "       TediOS 1.0.0 - Uninstaller"
echo "======================================"
echo
echo "Serão removidos:"
echo "- XFCE4"
echo "- Xorg e Xinit"
echo "- Componentes gráficos instalados pelo TediOS"
echo "- Configurações de inicialização do TediOS"
echo "- Aplicativo TediOS Update"
echo
echo "Serão mantidos:"
echo "- NetworkManager e componentes de rede"
echo "- DBus"
echo "- Áudio, PipeWire, ALSA e WirePlumber"
echo "- Firmwares e suporte USB"
echo "- Firefox"
echo "- Flatpak"
echo "- ONLYOFFICE"
echo "- Alpine Linux"
echo

printf "Deseja continuar? [y/N] "
read -r ANSWER

case "$ANSWER" in
    y|Y|yes|YES) ;;
    *)
        echo "Operação cancelada."
        exit 0
        ;;
esac

# --------------------------------------------------
# 3. REMOVER CONFIGURAÇÕES DE INICIALIZAÇÃO
# --------------------------------------------------

echo
echo "Removendo configurações do TediOS..."

for PROFILE in /home/*/.profile; do
    [ -f "$PROFILE" ] || continue

    TEMP_FILE="${PROFILE}.tedios-tmp"

    awk -v marker="$PROFILE_MARKER" '
        index($0, marker) {
            skip=1
            next
        }
        skip && /^$/ {
            next
        }
        skip && /TEDIOS_AUTO_START_XFCE/ {
            next
        }
        skip {
            skip=0
        }
        {
            print
        }
    ' "$PROFILE" > "$TEMP_FILE"

    cat "$TEMP_FILE" > "$PROFILE"
    rm -f "$TEMP_FILE"
done

for XINITRC in /home/*/.xinitrc; do
    [ -f "$XINITRC" ] || continue

    if grep -q 'dbus-run-session startxfce4' "$XINITRC"; then
        rm -f "$XINITRC"
    fi
done

echo "[OK] Configurações removidas."

# --------------------------------------------------
# 4. DESABILITAR SOMENTE SERVIÇOS GRÁFICOS
# --------------------------------------------------

echo
echo "Desabilitando serviços gráficos..."

rc-update del elogind default 2>/dev/null || true
rc-service elogind stop 2>/dev/null || true

# NetworkManager e DBus permanecem ativos.

# --------------------------------------------------
# 5. REMOVER COMPONENTES GRÁFICOS
# --------------------------------------------------

echo
echo "Removendo XFCE4 e componentes gráficos..."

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
    elogind \
    polkit-elogind \
    gvfs \
    thunar-volman \
    dbus-x11 \
    xorg-server-common \
    2>/dev/null || true

echo "[OK] Remoção dos componentes gráficos concluída."

# --------------------------------------------------
# 6. REMOVER TEDIOS UPDATE
# --------------------------------------------------

echo
echo "Removendo aplicativo TediOS Update..."

rm -rf "$UPDATE_DIR"
rm -f /usr/local/bin/tedios-update
rm -f /usr/share/applications/tedios-update.desktop

echo "[OK] TediOS Update removido."

# --------------------------------------------------
# 7. REMOVER REGISTRO DA VERSÃO
# --------------------------------------------------

echo
echo "Removendo registro do TediOS..."

rm -f "$VERSION_FILE"

rmdir /etc/tedios 2>/dev/null || true

# --------------------------------------------------
# 8. FINALIZAÇÃO
# --------------------------------------------------

echo
echo "======================================"
echo " TediOS 1.0.0 desinstalado."
echo "======================================"
echo
echo "Foram preservados:"
echo "- Rede e NetworkManager"
echo "- DBus"
echo "- Áudio"
echo "- Firmwares"
echo "- Firefox"
echo "- Flatpak e ONLYOFFICE"
echo
echo "TediOS Update também foi removido."
echo
echo "Reinicie o sistema para concluir."
echo
