#!/bin/sh

# TediOS - Alpine Linux Installer
# Tedi Company
# Version: 1.1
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

set -u

VERSION="1.1"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
RESET='\033[0m'

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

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

info "Versão do instalador: $VERSION"

if [ "$(id -u)" -ne 0 ]; then
    error "Execute este instalador como root."
fi

if [ ! -f /etc/alpine-release ]; then
    error "Este instalador foi desenvolvido para Alpine Linux."
fi

if ! command -v apk >/dev/null 2>&1; then
    error "O gerenciador apk não foi encontrado."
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
# 3. HABILITAR COMMUNITY
# --------------------------------------------------

REPOSITORIES="/etc/apk/repositories"

if [ ! -f "$REPOSITORIES" ]; then
    error "Arquivo /etc/apk/repositories não encontrado."
fi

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
# 4. ATUALIZAR ÍNDICES
# --------------------------------------------------

info "Atualizando os índices dos repositórios..."

apk update || error "Não foi possível atualizar os índices."

# IMPORTANTE:
# Não executar apk upgrade aqui.
# Atualizações do sistema serão gerenciadas
# pelo aplicativo TediOS Update, com autorização.

success "Índices atualizados. Nenhum pacote do sistema foi atualizado."

# --------------------------------------------------
# 5. REDE E FIRMWARE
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
# 6. DISPOSITIVOS USB
# --------------------------------------------------

info "Analisando dispositivos USB..."

if command -v lsusb >/dev/null 2>&1; then
    lsusb -nn || true
else
    warning "lsusb não está disponível."
fi

info "Os drivers USB compatíveis serão carregados quando disponíveis."

# --------------------------------------------------
# 7. SUPORTE LOGITECH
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
# 8. NETWORKMANAGER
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
# 9. XFCE4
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
# 10. FIREFOX
# --------------------------------------------------

info "Instalando Firefox..."

optional_package firefox

# --------------------------------------------------
# 11. ÁUDIO
# --------------------------------------------------

info "Instalando suporte de áudio..."

optional_package alsa-utils
optional_package pavucontrol
optional_package pipewire
optional_package pipewire-pulse
optional_package pipewire-alsa
optional_package wireplumber

# --------------------------------------------------
# 12. PERIFÉRICOS
# --------------------------------------------------

info "Instalando ferramentas adicionais..."

optional_package libinput
optional_package xf86-input-libinput

# --------------------------------------------------
# 13. FLATPAK E ONLYOFFICE
# --------------------------------------------------

info "Verificando suporte ao ONLYOFFICE..."

if [ "$ARCH" = "x86_64" ]; then
    optional_package flatpak

    if command -v flatpak >/dev/null 2>&1; then
        info "Configurando Flathub..."

        flatpak remote-add --system --if-not-exists \
            flathub https://dl.flathub.org/repo/flathub.flatpakrepo \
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
# 14. TEDIOS UPDATE - DEPENDÊNCIAS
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
# 15. VERIFICAR ARQUIVOS DO TEDIOS UPDATE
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
# 16. INSTALAR TEDIOS UPDATE
# --------------------------------------------------

info "Instalando TediOS Update..."

INSTALL_DIR="/opt/tedios-update"

mkdir -p "$INSTALL_DIR"
mkdir -p /usr/local/bin
mkdir -p /usr/share/applications

cp "$UPDATE_SOURCE/main.py" "$INSTALL_DIR/main.py"
cp "$UPDATE_SOURCE/updater.py" "$INSTALL_DIR/updater.py"
cp "$SCRIPT_DIR/updater.sh" "$INSTALL_DIR/updater.sh"

cp "$UPDATE_SOURCE/tedios-update.desktop" \
    /usr/share/applications/tedios-update.desktop

chmod 755 "$INSTALL_DIR/updater.sh"
chmod 644 "$INSTALL_DIR/main.py"
chmod 644 "$INSTALL_DIR/updater.py"
chmod 644 /usr/share/applications/tedios-update.desktop

# --------------------------------------------------
# 17. CRIAR COMANDO DO APLICATIVO
# --------------------------------------------------

cat > /usr/local/bin/tedios-update <<'EOF'
#!/bin/sh
exec python3 /opt/tedios-update/main.py "$@"
EOF

chmod 755 /usr/local/bin/tedios-update

success "TediOS Update instalado."

# --------------------------------------------------
# 18. ESCOLHER USUÁRIO
# --------------------------------------------------

printf "\n"

info "Escolha um usuário normal para iniciar o XFCE."

while true; do
    printf "Nome do usuário: "
    read TARGET_USER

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

USER_HOME="$(awk -F: -v user="$TARGET_USER" '$1 == user {print $6}' /etc/passwd)"

if [ -z "$USER_HOME" ] || [ ! -d "$USER_HOME" ]; then
    error "Não foi possível localizar a pasta pessoal."
fi

USER_GROUP="$(id -gn "$TARGET_USER")"

success "Usuário selecionado: $TARGET_USER"

# --------------------------------------------------
# 19. GRUPOS
# --------------------------------------------------

info "Configurando permissões de periféricos..."

for GROUP in video audio input; do
    if grep -q "^${GROUP}:" /etc/group; then
        adduser "$TARGET_USER" "$GROUP" || true
    fi
done

success "Verificação de grupos concluída."

# --------------------------------------------------
# 20. CONFIGURAR XFCE
# --------------------------------------------------

info "Configurando inicialização do XFCE..."

XINITRC="$USER_HOME/.xinitrc"

cat > "$XINITRC" <<'EOF'
#!/bin/sh
exec dbus-run-session startxfce4
EOF

chown "$TARGET_USER":"$USER_GROUP" "$XINITRC"
chmod 755 "$XINITRC"

# --------------------------------------------------
# 21. INICIALIZAÇÃO AUTOMÁTICA
# --------------------------------------------------

PROFILE="$USER_HOME/.profile"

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

chown "$TARGET_USER":"$USER_GROUP" "$PROFILE"

success "Inicialização automática do XFCE configurada."

# --------------------------------------------------
# 22. FINALIZAÇÃO
# --------------------------------------------------

printf "\n"
printf "${GREEN}====================================${RESET}\n"
printf "${GREEN}       TEDIOS INSTALADA!            ${RESET}\n"
printf "${GREEN}====================================${RESET}\n"
printf "\n"

success "Instalação principal concluída."

printf "\n"
printf "Versão do instalador: %s\n" "$VERSION"
printf "Arquitetura: %s\n" "$ARCH"
printf "Usuário: %s\n" "$TARGET_USER"
printf "Ambiente gráfico: XFCE4\n"
printf "Gerenciador de rede: NetworkManager\n"
printf "Atualizações: TediOS Update\n"

printf "\n"
warning "O instalador não executou apk upgrade."
warning "As atualizações do sistema deverão ser autorizadas pelo usuário."

printf "\n"
info "Para abrir o aplicativo, utilize:"
printf "tedios-update\n"

printf "\n"
warning "Reinicie o computador para aplicar todas as configurações."

printf "Comando para reiniciar:\n"
printf "reboot\n"
printf "\n"
