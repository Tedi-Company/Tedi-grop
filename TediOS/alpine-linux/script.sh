#!/bin/sh

# TediOS - Alpine Linux Installer
# Tedi Company
# TediOS Version: 1.0.0
# Installer Version: 1.1

set -eu

TEDIOS_VERSION="1.0.0"
INSTALLER_VERSION="1.1"

VERSION_DIR="/etc/tedios"
UPDATE_DIR="/var/lib/tedios-update"

VERSION_FILE="$VERSION_DIR/version.json"
HISTORY_FILE="$UPDATE_DIR/installed_versions.json"
PACKAGE_MANIFEST="$UPDATE_DIR/preexisting-packages.txt"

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
# 1. Verificações iniciais
# --------------------------------------------------

clear 2>/dev/null || true

printf "\n"
printf "${GREEN}====================================${RESET}\n"
printf "${GREEN}          TEDIOS INSTALLER          ${RESET}\n"
printf "${GREEN}====================================${RESET}\n"
printf "\n"

info "TediOS: $TEDIOS_VERSION"
info "Instalador: $INSTALLER_VERSION"

if [ "$(id -u)" -ne 0 ]; then
    error "Execute este instalador como root."
fi

if [ ! -f /etc/alpine-release ]; then
    error "Este instalador foi desenvolvido para Alpine Linux."
fi

if ! command -v apk >/dev/null 2>&1; then
    error "O gerenciador apk não foi encontrado."
fi

# Não permite sobrescrever uma instalação existente.
if [ -f "$VERSION_FILE" ]; then
    error "Já existe uma instalação TediOS registrada."
fi

# --------------------------------------------------
# 2. Detectar arquitetura
# --------------------------------------------------

ARCH="$(apk --print-arch 2>/dev/null || uname -m)"
KERNEL_ARCH="$(uname -m)"

info "Arquitetura Alpine: $ARCH"
info "Arquitetura do kernel: $KERNEL_ARCH"
info "Versão do Alpine: $(cat /etc/alpine-release)"

case "$ARCH" in
    x86_64|x86|aarch64|armhf|armv7|armv7l|ppc64le|s390x|riscv64)
        success "Arquitetura reconhecida."
        ;;
    *)
        warning "Arquitetura não testada: $ARCH"
        warning "O apk tentará utilizar os pacotes disponíveis."
        ;;
esac

# --------------------------------------------------
# 3. Criar diretórios e registrar estado anterior
# --------------------------------------------------

info "Preparando os registros da instalação..."

mkdir -p "$VERSION_DIR" "$UPDATE_DIR"

if [ -f /etc/apk/repositories ]; then
    cp -p /etc/apk/repositories \
        "$UPDATE_DIR/repositories.before"
fi

# Registra os pacotes que já existiam antes da instalação.
# O desinstalador poderá usar esta lista para preservá-los.

: > "$PACKAGE_MANIFEST"

PACKAGES="
networkmanager
networkmanager-wifi
networkmanager-openrc
network-manager-applet
linux-firmware
wireless-regdb
usbutils
kmod
dbus
xorg-server
xinit
xf86-input-libinput
xfce4
xfce4-terminal
elogind
polkit-elogind
gvfs
thunar-volman
dbus-x11
firefox
alsa-utils
pavucontrol
pipewire
pipewire-pulse
pipewire-alsa
wireplumber
libinput
flatpak
"

for PACKAGE in $PACKAGES; do
    if apk info -e "$PACKAGE" >/dev/null 2>&1; then
        printf '%s\n' "$PACKAGE" >> "$PACKAGE_MANIFEST"
    fi
done

success "Estado anterior dos pacotes registrado."

# --------------------------------------------------
# 4. Habilitar repositório community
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
# 5. Atualizar índices dos repositórios
# --------------------------------------------------

info "Atualizando os índices dos repositórios..."

apk update || error "Não foi possível atualizar os repositórios."

# Não executar apk upgrade automaticamente.
# Atualizações do Alpine serão tratadas separadamente.

# --------------------------------------------------
# 6. Instalar rede e firmware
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
# 7. Detectar dispositivos USB
# --------------------------------------------------

info "Analisando dispositivos USB..."

if command -v lsusb >/dev/null 2>&1; then
    lsusb -nn || true
else
    warning "lsusb não está disponível."
fi

info "Os drivers USB compatíveis serão carregados pelo kernel quando disponíveis."

# --------------------------------------------------
# 8. Suporte a Logitech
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
# 9. Configurar NetworkManager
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
# 10. Instalar XFCE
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

success "Ambiente gráfico instalado."

rc-update add elogind default || true
rc-service elogind start || true

# --------------------------------------------------
# 11. Firefox
# --------------------------------------------------

info "Instalando Firefox..."

optional_package firefox

# --------------------------------------------------
# 12. Áudio
# --------------------------------------------------

info "Instalando suporte de áudio..."

optional_package alsa-utils
optional_package pavucontrol
optional_package pipewire
optional_package pipewire-pulse
optional_package pipewire-alsa
optional_package wireplumber

# --------------------------------------------------
# 13. Ferramentas de periféricos
# --------------------------------------------------

info "Instalando ferramentas adicionais..."

optional_package libinput
optional_package xf86-input-libinput

# --------------------------------------------------
# 14. Flatpak e ONLYOFFICE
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
    warning "A instalação automática do ONLYOFFICE está limitada a x86_64."
fi

# --------------------------------------------------
# 15. Escolher usuário normal
# --------------------------------------------------

printf "\n"

info "Escolha um usuário normal para iniciar o XFCE."
info "O instalador não habilita login automático como root."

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
        warning "Escolha um usuário normal com UID igual ou superior a 1000."
        continue
    fi

    break
done

USER_HOME="$(awk -F: -v user="$TARGET_USER" \
    '$1 == user {print $6}' /etc/passwd)"

if [ -z "$USER_HOME" ] || [ ! -d "$USER_HOME" ]; then
    error "Não foi possível localizar a pasta pessoal do usuário."
fi

success "Usuário selecionado: $TARGET_USER"

# --------------------------------------------------
# 16. Grupos de permissões
# --------------------------------------------------

info "Configurando permissões de periféricos..."

for GROUP in video audio input; do
    if grep -q "^${GROUP}:" /etc/group; then
        adduser "$TARGET_USER" "$GROUP" || true
    fi
done

success "Verificação de grupos concluída."

# --------------------------------------------------
# 17. Configurar XFCE
# --------------------------------------------------

info "Configurando inicialização do XFCE..."

XINITRC="$USER_HOME/.xinitrc"
PROFILE="$USER_HOME/.profile"

# Guardar configurações anteriores para a desinstalação.

if [ -f "$XINITRC" ]; then
    cp -p "$XINITRC" "$UPDATE_DIR/xinitrc.before"
    printf '%s\n' "yes" > "$UPDATE_DIR/xinitrc.existed"
else
    printf '%s\n' "no" > "$UPDATE_DIR/xinitrc.existed"
fi

if [ -f "$PROFILE" ]; then
    cp -p "$PROFILE" "$UPDATE_DIR/profile.before"
    printf '%s\n' "yes" > "$UPDATE_DIR/profile.existed"
else
    printf '%s\n' "no" > "$UPDATE_DIR/profile.existed"
fi

cat > "$XINITRC" <<'EOF'
#!/bin/sh
exec dbus-run-session startxfce4
EOF

chown "$TARGET_USER":"$(id -gn "$TARGET_USER")" "$XINITRC"
chmod 755 "$XINITRC"

# --------------------------------------------------
# 18. Inicialização automática no primeiro terminal
# --------------------------------------------------

if [ ! -f "$PROFILE" ]; then
    touch "$PROFILE"
fi

if ! grep -q 'TEDIOS_AUTO_START_XFCE' "$PROFILE"; then
    cat >> "$PROFILE" <<'EOF'

# TEDIOS_AUTO_START_XFCE
# Inicia o XFCE ao entrar no primeiro terminal local.
if [ -z "$DISPLAY" ] && [ -z "$SSH_CONNECTION" ] && \
   [ "$(tty 2>/dev/null)" = "/dev/tty1" ]; then
    exec startx
fi
EOF
fi

chown "$TARGET_USER":"$(id -gn "$TARGET_USER")" "$PROFILE"

success "Inicialização do XFCE configurada."

# Registrar usuário configurado.
printf '%s\n' "$TARGET_USER" > "$UPDATE_DIR/desktop-user"

# --------------------------------------------------
# 19. Registrar versão instalada
# --------------------------------------------------

info "Registrando TediOS $TEDIOS_VERSION..."

cat > "$VERSION_FILE" <<EOF
{
    "name": "TediOS",
    "version": "$TEDIOS_VERSION",
    "channel": "stable"
}
EOF

cat > "$HISTORY_FILE" <<EOF
{
    "versions": [
        {
            "version": "$TEDIOS_VERSION"
        }
    ]
}
EOF

chmod 644 "$VERSION_FILE"
chmod 644 "$HISTORY_FILE"

success "Versão $TEDIOS_VERSION registrada."
success "Histórico de versões criado."

# --------------------------------------------------
# 20. Finalização
# --------------------------------------------------

printf "\n"
printf "${GREEN}====================================${RESET}\n"
printf "${GREEN}          TEDIOS INSTALADA!         ${RESET}\n"
printf "${GREEN}====================================${RESET}\n"
printf "\n"

success "Instalação principal concluída."

printf "\n"
printf "TediOS: %s\n" "$TEDIOS_VERSION"
printf "Arquitetura: %s\n" "$ARCH"
printf "Usuário: %s\n" "$TARGET_USER"
printf "Ambiente gráfico: XFCE4\n"
printf "Gerenciador de rede: NetworkManager\n"

printf "\n"
warning "Reinicie o computador para aplicar todas as configurações."

printf "\n"
printf "Comando para reiniciar:\n"
printf "reboot\n"
printf "\n"
