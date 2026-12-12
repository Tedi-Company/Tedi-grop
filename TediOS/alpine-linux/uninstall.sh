#!/bin/sh

# TediOS Update - Uninstaller
# Tedi Company
# Version: 1.0

set -e

INSTALL_DIR="/opt/tedios-update"
APP_FILE="/usr/share/applications/tedios-update.desktop"
LAUNCHER="/usr/local/bin/tedios-update"

echo "================================"
echo "       TEDIOS UPDATE"
echo "          UNINSTALL"
echo "================================"

# Verificar permissões de root
if [ "$(id -u)" -ne 0 ]; then
    echo ""
    echo "[ERRO] Este script precisa ser executado como root."
    echo "Execute-o novamente após entrar como root."
    exit 1
fi

echo ""
echo "Esta operação removerá o TediOS Update."
echo ""
echo "O sistema TediOS e seus arquivos pessoais"
echo "permanecerão intactos."
echo ""

printf "Deseja continuar? [y/N] "
read -r answer

case "$answer" in
    y|Y|yes|YES)
        ;;
    *)
        echo ""
        echo "Desinstalação cancelada."
        exit 0
        ;;
esac

echo ""
echo "Removendo TediOS Update..."

# Remover arquivos do aplicativo
if [ -d "$INSTALL_DIR" ]; then
    rm -rf "$INSTALL_DIR"
    echo "[OK] Arquivos do aplicativo removidos."
else
    echo "[AVISO] Diretório do aplicativo não encontrado."
fi

# Remover comando de inicialização
if [ -f "$LAUNCHER" ]; then
    rm -f "$LAUNCHER"
    echo "[OK] Comando removido."
else
    echo "[AVISO] Comando não encontrado."
fi

# Remover atalho gráfico
if [ -f "$APP_FILE" ]; then
    rm -f "$APP_FILE"
    echo "[OK] Atalho gráfico removido."
else
    echo "[AVISO] Atalho gráfico não encontrado."
fi

echo ""
echo "================================"
echo "  TEDIOS UPDATE REMOVIDO!"
echo "================================"
echo ""
echo "A instalação do TediOS permanece intacta."
echo "Seus arquivos pessoais não foram alterados."
echo ""
