#!/bin/sh

# TediOS - Alpine Linux Installer
# Tedi Company
# Installer Version: 1.2
# TediOS Version: 1.0.0
#
# Instala:
# - XFCE4
# - NetworkManager e interface gráfica
# - Firmwares e suporte USB
# - Suporte a dispositivos Logitech
# - Firefox
# - Áudio e periféricos
# - ONLYOFFICE via Flatpak, quando compatível
# - TediOS Update (Python + GTK 3)
#
# Execute como root:
# sh script.sh

set -eu

INSTALLER_VERSION="1.2"
TEDIOS_VERSION="1.0.0"

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

VERSION_DIR="/etc/tedios"
UPDATE_DATA_DIR="/var/lib/tedios-update"
VERSION_FILE="$VERSION_DIR/version.json"
HISTORY_FILE="$UPDATE_DATA_DIR/installed_versions.json"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
RESET='\033[0m'

info() {
    printf "${BLUE}[TediOS]${RESET} %s\n" "$1"
}

success() {
    printf "${GREEN}[OK]${RESET} %s\n" "$1"
}

warning() {
    printf "${YELLOW}[AVISO]${RESET} %s\n" "$1"
}

error() {
    printf "${RED}[ERRO]${RESET} %s\n" "$1"
    exit 1
}

optional_package() {
    PACKAGE="$1"

    info "Tentando instalar: $PACKAGE"

    if apk add "$PACKAGE"; then
        success "$PACKAGE instalado."
    else
        warning "Não foi possível instalar $PACKAGE. Continuando."
    fi
}

# --------------------------------------------------
# 1. VERIFICAÇÕES INICIAIS
# --------------------------------------------------

clear 2>/dev/null || true

printf "\n"
printf "${GREEN}====================================${RESET}\n"
printf "${GREEN}          TEDIOS INSTALLER          ${RESET}\n"
printf "${GREEN}====================================${RESET}\n"
printf "\n"

info "Versão do instalador: $INSTALLER_VERSION"
info "Versão do TediOS: $TEDIOS_VERSION"

if [ "$(id -u)" -ne 0 ]; then
    error "Execute este instalador como root."
fi

if [ ! -f /etc/alpine-release ]; then
    error "Este instalador foi desenvolvido para Alpine Linux."
fi

if ! command -v apk >/dev/null 2>&1; then
    error "O gerenciador apk não foi encontrado."
fi

if [ -f "$VERSION_FILE" ]; then
    error "Já existe uma instalação TediOS registrada."
fi

if [ ! -d "$SCRIPT_DIR/TediOS-Update" ]; then
    error "A pasta TediOS-Update não foi encontrada."
fi

# --------------------------------------------------
# 2. DETECTAR ARQUITETURA
# --------------------------------------------------

ARCH="$(apk --print-arch 2>/dev/null || uname -m)"
KERNEL_ARCH="$(uname -m)"

info "Arquitetura reconhecida pelo Alpine: $ARCH"
info "Arquitetura do kernel: $KERNEL_ARCH"
info "Versão do Alpine: $(cat /etc/alpine-release)"

case "$ARCH" in
    x86_64|x86|aarch64|armhf|armv7|armv7l|ppc64le|s390x|riscv64)
        success "Arquitetura reconhecida."
        ;;
    *)
        warning "Arquitetura não testada: $ARCH"
        ;;
esac

# --------------------------------------------------
# 3. PREPARAR REGISTROS E BACKUPS
# --------------------------------------------------

info "Preparando registros da instalação..."

mkdir -p "$VERSION_DIR"
mkdir -p "$UPDATE_DATA_DIR"

# Guardar os repositórios originais.

if [ -f /etc/apk/repositories ]; then
    cp -p /etc/apk/repositories \
        "$UPDATE_DATA_DIR/repositories.before"
else
    error "Arquivo /etc/apk/repositories não encontrado."
fi

# Registrar os pacotes que já estavam instalados.
# O desinstalador utilizará este registro para preservá-los.

apk info > "$UPDATE_DATA_DIR/packages-before.txt" \
    || error "Não foi possível registrar os pacotes existentes."

success "Pacotes existentes registrados."

# --------------------------------------------------
# 4. HABILITAR COMMUNITY
# --------------------------------------------------

REPOSITORIES="/etc/apk/repositories"

info "Verificando repositório community..."

if grep -q '^[[:space:]]*#.*\/community' "$REPOSITORIES"; then
    sed -i 's/^[[:space:]]*#\(.*\/community.*\)$/\1/' "$REPOSITORIES"
fi

if ! grep -q '^[[:space:]]*[^#].*\/community' "$REPOSITORIES"; then
    ALPINE_BRANCH="v$(cut -d. -f1-2 /etc/alpine-release)"

    if grep -q '/edge/' "$REPOSITORIES"; then
        COMMUNITY_URL="https://dl-cdn.alpinelinux.org/alpine/edge/community"
    else
        COMMUNITY_URL="https://dl-cdn.alpinelinux.org/alpine/$ALPINE_BRANCH/community"
    fi

    printf '%s\n' "$COMMUNITY_URL" >> "$REPOSITORIES"
fi

success "Repositório community habilitado."

# --------------------------------------------------
# 5. ATUALIZAR ÍNDICES
# --------------------------------------------------

info "Atualizando os índices dos repositórios..."

apk update || error "Não foi possível atualizar os índices."

# Não executar apk upgrade.
# As atualizações do Alpine serão gerenciadas separadamente
# pelo TediOS Update, com autorização do usuário.

success "Índices atualizados."

# --------------------------------------------------
# 6. REDE E FIRMWARE
# --------------------------------------------------

info "Instalando suporte de rede..."

apk add \
    networkmanager \
    networkmanager-wifi \
    networkmanager-openrc \
    network-manager-applet \
    linux-firmware \
    wireless-regdb \
    usbutils \
    kmod \
    dbus \
    || error "Falha ao instalar os componentes essenciais de rede."

success "Componentes principais de rede instalados."

# --------------------------------------------------
# 7. DISPOSITIVOS USB
# --------------------------------------------------

info "Analisando dispositivos USB..."

if command -v lsusb >/dev/null 2>&1; then
    lsusb -nn || true
else
    warning "lsusb não está disponível."
fi

info "Os drivers USB compatíveis serão carregados quando disponíveis."

# --------------------------------------------------
# 8. SUPORTE LOGITECH
# --------------------------------------------------

info "Verificando módulos HID da Logitech..."

if command -v modprobe >/dev/null 2>&1; then
    modprobe hid_logitech_dj 2>/dev/null || true
    modprobe hid_logitech_hidpp 2>/dev/null || true
else
    warning "modprobe não está disponível."
fi

success "Verificação dos módulos Logitech concluída."

# --------------------------------------------------
# 9. NETWORKMANAGER
# --------------------------------------------------

info "Configurando NetworkManager..."

rc-update add dbus default || true

rc-update add networkmanager default \
    || error "Não foi possível habilitar o NetworkManager."

rc-service dbus start || true

rc-service networkmanager start \
    || warning "NetworkManager será iniciado no próximo boot."

success "NetworkManager configurado."

# --------------------------------------------------
# 10. XFCE4
# --------------------------------------------------

info "Instalando componentes do XFCE..."

apk add \
    xorg-server \
    xinit \
    xf86-input-libinput \
    xfce4 \
    xfce4-terminal \
    elogind \
    polkit-elogind \
    gvfs \
    thunar-volman \
    dbus-x11 \
    || error "Falha ao instalar os componentes essenciais do XFCE."

success "XFCE4 instalado."

rc-update add elogind default || true
rc-service elogind start || true

# --------------------------------------------------
# 11. FIREFOX
# --------------------------------------------------

info "Instalando Firefox..."

optional_package firefox

# --------------------------------------------------
# 12. ÁUDIO
# --------------------------------------------------

info "Instalando suporte de áudio..."

optional_package alsa-utils
optional_package pavucontrol
optional_package pipewire
optional_package pipewire-pulse
optional_package pipewire-alsa
optional_package wireplumber

# --------------------------------------------------
# 13. PERIFÉRICOS
# --------------------------------------------------

info "Instalando ferramentas adicionais..."

optional_package libinput
optional_package xf86-input-libinput

# --------------------------------------------------
# 14. FLATPAK E ONLYOFFICE
# --------------------------------------------------

info "Verificando suporte ao ONLYOFFICE..."

if [ "$ARCH" = "x86_64" ]; then
    optional_package flatpak

    if command -v flatpak >/dev/null 2>&1; then
        info "Configurando Flathub..."

        flatpak remote-add --system --if-not-exists \
            flathub \
            https://dl.flathub.org/repo/flathub.flatpakrepo \
            || warning "Não foi possível configurar Flathub."

        info "Tentando instalar ONLYOFFICE..."

        flatpak install --system -y flathub \
            org.onlyoffice.desktopeditors \
            || warning "ONLYOFFICE não pôde ser instalado."
    fi
else
    warning "A instalação automática do ONLYOFFICE foi limitada a x86_64."
fi

# --------------------------------------------------
# 15. DEPENDÊNCIAS DO TEDIOS UPDATE
# --------------------------------------------------

info "Instalando dependências do TediOS Update..."

apk add \
    python3 \
    py3-gobject3 \
    gtk+3.0 \
    curl \
    || error "Não foi possível instalar as dependências do TediOS Update."

success "Dependências do TediOS Update instaladas."

# --------------------------------------------------
# 16. VERIFICAR ARQUIVOS DO TEDIOS UPDATE
# --------------------------------------------------

UPDATE_SOURCE="$SCRIPT_DIR/TediOS-Update"

if [ ! -f "$UPDATE_SOURCE/main.py" ]; then
    error "TediOS-Update/main.py não encontrado."
fi

if [ ! -f "$UPDATE_SOURCE/updater.py" ]; then
    error "TediOS-Update/updater.py não encontrado."
fi

if [ ! -f "$UPDATE_SOURCE/tedios-update.desktop" ]; then
    error "TediOS-Update/tedios-update.desktop não encontrado."
fi

if [ ! -f "$SCRIPT_DIR/updater.sh" ]; then
    error "updater.sh não encontrado."
fi

# --------------------------------------------------
# 17. INSTALAR TEDIOS UPDATE
# --------------------------------------------------

info "Instalando TediOS Update..."

INSTALL_DIR="/opt/tedios-update"

mkdir -p "$INSTALL_DIR"
mkdir -p /usr/local/bin
mkdir -p /usr/share/applications

cp "$UPDATE_SOURCE/main.py" \
    "$INSTALL_DIR/main.py"

cp "$UPDATE_SOURCE/updater.py" \
    "$INSTALL_DIR/updater.py"

cp "$SCRIPT_DIR/updater.sh" \
    "$INSTALL_DIR/updater.sh"

cp "$UPDATE_SOURCE/tedios-update.desktop" \
    /usr/share/applications/tedios-update.desktop

chmod 755 "$INSTALL_DIR/updater.sh"
chmod 644 "$INSTALL_DIR/main.py"
chmod 644 "$INSTALL_DIR/updater.py"
chmod 644 /usr/share/applications/tedios-update.desktop

# --------------------------------------------------
# 18. CRIAR COMANDO DO APLICATIVO
# --------------------------------------------------

cat > /usr/local/bin/tedios-update <<'EOF'
#!/bin/sh
exec python3 /opt/tedios-update/main.py "$@"
EOF

chmod 755 /usr/local/bin/tedios-update

success "TediOS Update instalado."

# --------------------------------------------------
# 19. ESCOLHER USUÁRIO
# --------------------------------------------------

printf "\n"

info "Escolha um usuário normal para iniciar o XFCE."

while true; do
    printf "Nome do usuário: "
    read -r TARGET_USER

    if [ -z "$TARGET_USER" ]; then
        warning "Digite um nome de usuário."
        continue
    fi

    if ! id "$TARGET_USER" >/dev/null 2>&1; then
        warning "Esse usuário não existe."
        continue
    fi

    USER_UID="$(id -u "$TARGET_USER")"

    if [ "$USER_UID" -lt 1000 ]; then
        warning "Escolha um usuário com UID igual ou superior a 1000."
        continue
    fi

    break
done

USER_HOME="$(awk -F: -v user="$TARGET_USER" \
    '$1 == user {print $6}' /etc/passwd)"

if [ -z "$USER_HOME" ] || [ ! -d "$USER_HOME" ]; then
    error "Não foi possível localizar a pasta pessoal."
fi

USER_GROUP="$(id -gn "$TARGET_USER")"

success "Usuário selecionado: $TARGET_USER"

# --------------------------------------------------
# 20. GRUPOS
# --------------------------------------------------

info "Configurando permissões de periféricos..."

for GROUP in video audio input; do
    if grep -q "^${GROUP}:" /etc/group; then
        adduser "$TARGET_USER" "$GROUP" || true
    fi
done

success "Verificação de grupos concluída."

# --------------------------------------------------
# 21. BACKUP DAS CONFIGURAÇÕES DO USUÁRIO
# --------------------------------------------------

info "Salvando configurações anteriores do usuário..."

XINITRC="$USER_HOME/.xinitrc"
PROFILE="$USER_HOME/.profile"

if [ -f "$XINITRC" ]; then
    cp -p "$XINITRC" "$UPDATE_DATA_DIR/xinitrc.before"
    printf '%s\n' "yes" > "$UPDATE_DATA_DIR/xinitrc.existed"
else
    printf '%s\n' "no" > "$UPDATE_DATA_DIR/xinitrc.existed"
fi

if [ -f "$PROFILE" ]; then
    cp -p "$PROFILE" "$UPDATE_DATA_DIR/profile.before"
    printf '%s\n' "yes" > "$UPDATE_DATA_DIR/profile.existed"
else
    printf '%s\n' "no" > "$UPDATE_DATA_DIR/profile.existed"
fi

printf '%s\n' "$TARGET_USER" > "$UPDATE_DATA_DIR/desktop-user"

# --------------------------------------------------
# 22. CONFIGURAR XFCE
# --------------------------------------------------

info "Configurando inicialização do XFCE..."

cat > "$XINITRC" <<'EOF'
#!/bin/sh
exec dbus-run-session startxfce4
EOF

chown "$TARGET_USER:$USER_GROUP" "$XINITRC"
chmod 755 "$XINITRC"

# --------------------------------------------------
# 23. INICIALIZAÇÃO AUTOMÁTICA
# --------------------------------------------------

if [ ! -f "$PROFILE" ]; then
    touch "$PROFILE"
fi

if ! grep -q 'TEDIOS_AUTO_START_XFCE' "$PROFILE"; then
    cat >> "$PROFILE" <<'EOF'

# TEDIOS_AUTO_START_XFCE
if [ -z "$DISPLAY" ] && [ -z "$SSH_CONNECTION" ] && \
   [ "$(tty 2>/dev/null)" = "/dev/tty1" ]; then
    exec startx
fi
EOF
fi

chown "$TARGET_USER:$USER_GROUP" "$PROFILE"

success "Inicialização automática do XFCE configurada."

# --------------------------------------------------
# 24. REGISTRAR VERSÃO INSTALADA
# --------------------------------------------------

info "Registrando versão inicial do TediOS..."

VERSION_TEMP="$VERSION_FILE.tmp"
HISTORY_TEMP="$HISTORY_FILE.tmp"

cat > "$VERSION_TEMP" <<EOF
{
    "name": "TediOS",
    "version": "$TEDIOS_VERSION",
    "channel": "stable"
}
EOF

cat > "$HISTORY_TEMP" <<EOF
{
    "versions": [
        {
            "version": "$TEDIOS_VERSION"
        }
    ]
}
EOF

chmod 644 "$VERSION_TEMP"
chmod 644 "$HISTORY_TEMP"

mv "$VERSION_TEMP" "$VERSION_FILE"
mv "$HISTORY_TEMP" "$HISTORY_FILE"

success "Versão $TEDIOS_VERSION registrada."
success "Histórico de versões criado."

# --------------------------------------------------
# 25. FINALIZAÇÃO
# --------------------------------------------------

printf "\n"
printf "${GREEN}====================================${RESET}\n"
printf "${GREEN}          TEDIOS INSTALADA!         ${RESET}\n"
printf "${GREEN}====================================${RESET}\n"
printf "\n"

success "Instalação principal concluída."

printf "\n"
printf "Versão do instalador: %s\n" "$INSTALLER_VERSION"
printf "Versão do TediOS: %s\n" "$TEDIOS_VERSION"
printf "Arquitetura: %s\n" "$ARCH"
printf "Usuário: %s\n" "$TARGET_USER"
printf "Ambiente gráfico: XFCE4\n"
printf "Gerenciador de rede: NetworkManager\n"
printf "Atualizações: TediOS Update\n"

printf "\n"

warning "O instalador utilizou apk update."
warning "Nenhum apk upgrade foi executado."

printf "\n"
info "Para abrir o aplicativo, utilize:"
printf "tedios-update\n"

printf "\n"
warning "Reinicie o computador para aplicar todas as configurações."

printf "Comando para reiniciar:\n"
printf "reboot\n"
printf "\n"
