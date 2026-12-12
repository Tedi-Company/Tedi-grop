#!/usr/bin/env python3

# TediOS Update
# Version: 2.0
# Python 3 + GTK 3
# Desktop environment: XFCE4

import gi
import subprocess
import threading
import os
import sys
import json

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

APP_NAME = "TediOS Update"
APP_VERSION = "2.0"

APP_DIR = "/opt/tedios-update"
UPDATER_PATH = os.path.join(APP_DIR, "updater.py")


class TediOSUpdate(Gtk.Application):

    def __init__(self):
        super().__init__(
            application_id="com.tedi-company.tedios-update",
            flags=0
        )

        self.window = None
        self.status_label = None
        self.results_view = None

        self.check_button = None
        self.install_button = None
        self.uninstall_button = None

        self.installed_version = None
        self.available_versions = []

        self.busy = False

    # --------------------------------------------------
    # APPLICATION
    # --------------------------------------------------

    def do_activate(self):

        if self.window:
            self.window.present()
            return

        self.create_window()
        self.window.show_all()

        self.set_action_buttons(False)

    # --------------------------------------------------
    # MAIN WINDOW
    # --------------------------------------------------

    def create_window(self):

        self.window = Gtk.ApplicationWindow(
            application=self,
            title=APP_NAME
        )

        self.window.set_default_size(700, 500)
        self.window.set_position(Gtk.WindowPosition.CENTER)

        main_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )

        main_box.set_margin_start(22)
        main_box.set_margin_end(22)
        main_box.set_margin_top(20)
        main_box.set_margin_bottom(20)

        self.window.add(main_box)

        # HEADER

        header = Gtk.Label()
        header.set_markup(
            "<span size='xx-large' weight='bold'>TediOS Update</span>"
        )
        header.set_halign(Gtk.Align.START)

        main_box.pack_start(header, False, False, 0)

        subtitle = Gtk.Label(
            label="Gerenciador de atualizações do TediOS"
        )
        subtitle.set_halign(Gtk.Align.START)

        main_box.pack_start(subtitle, False, False, 0)

        main_box.pack_start(
            Gtk.Separator(
                orientation=Gtk.Orientation.HORIZONTAL
            ),
            False,
            False,
            5
        )

        # STATUS

        self.status_label = Gtk.Label(
            label="Pronto para verificar atualizações."
        )

        self.status_label.set_halign(Gtk.Align.START)

        main_box.pack_start(
            self.status_label,
            False,
            False,
            5
        )

        # RESULTS

        results_frame = Gtk.Frame(
            label="Informações e resultados"
        )

        results_scroll = Gtk.ScrolledWindow()

        results_scroll.set_policy(
            Gtk.PolicyType.AUTOMATIC,
            Gtk.PolicyType.AUTOMATIC
        )

        self.results_view = Gtk.TextView()
        self.results_view.set_editable(False)
        self.results_view.set_cursor_visible(False)
        self.results_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)

        results_scroll.add(self.results_view)
        results_frame.add(results_scroll)

        main_box.pack_start(
            results_frame,
            True,
            True,
            5
        )

        # ACTION BUTTONS

        action_box = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10
        )

        self.check_button = Gtk.Button(
            label="Verificar atualizações"
        )
        self.check_button.connect(
            "clicked",
            self.on_check_updates
        )

        action_box.pack_start(
            self.check_button,
            True,
            True,
            0
        )

        self.install_button = Gtk.Button(
            label="Instalar atualização"
        )
        self.install_button.connect(
            "clicked",
            self.on_install_update
        )

        action_box.pack_start(
            self.install_button,
            True,
            True,
            0
        )

        self.uninstall_button = Gtk.Button(
            label="Desinstalar versão"
        )
        self.uninstall_button.connect(
            "clicked",
            self.on_uninstall_version
        )

        action_box.pack_start(
            self.uninstall_button,
            True,
            True,
            0
        )

        main_box.pack_start(
            action_box,
            False,
            False,
            5
        )

        # CLOSE BUTTON

        close_button = Gtk.Button(
            label="Fechar"
        )

        close_button.connect(
            "clicked",
            lambda button: self.quit()
        )

        main_box.pack_start(
            close_button,
            False,
            False,
            0
        )

        # FOOTER

        footer = Gtk.Label(
            label=f"TediOS Update {APP_VERSION}"
        )

        footer.set_halign(Gtk.Align.END)

        main_box.pack_start(
            footer,
            False,
            False,
            0
        )

    # --------------------------------------------------
    # BUTTON STATE
    # --------------------------------------------------

    def set_action_buttons(self, enabled):

        self.check_button.set_sensitive(enabled)

        self.install_button.set_sensitive(
            enabled and bool(self.available_versions)
        )

        self.uninstall_button.set_sensitive(
            enabled and self.installed_version is not None
        )

    # --------------------------------------------------
    # CHECK UPDATES
    # --------------------------------------------------

    def on_check_updates(self, button):

        if self.busy:
            return

        if not os.path.isfile(UPDATER_PATH):
            self.show_error(
                "O arquivo updater.py não foi encontrado em:\n"
                + UPDATER_PATH
            )
            return

        self.start_operation(
            "Verificando atualizações...",
            ["--check"],
            "check"
        )

    # --------------------------------------------------
    # INSTALL UPDATE
    # --------------------------------------------------

    def on_install_update(self, button):

        if self.busy:
            return

        if not self.available_versions:
            self.show_info(
                "Nenhuma atualização disponível.\n"
                "Verifique novamente antes de continuar."
            )
            return

        version = self.choose_version()

        if not version:
            return

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Confirmar atualização"
        )

        dialog.format_secondary_text(
            f"Você deseja instalar a versão {version}?\n\n"
            "O TediOS Update executará o script dessa versão.\n"
            "A operação só continuará após sua autorização."
        )

        response = dialog.run()
        dialog.destroy()

        if response != Gtk.ResponseType.YES:
            return

        self.start_operation(
            f"Instalando TediOS {version}...",
            ["--install", version],
            "install"
        )

    # --------------------------------------------------
    # UNINSTALL VERSION
    # --------------------------------------------------

    def on_uninstall_version(self, button):

        if self.busy:
            return

        if not self.installed_version:
            self.show_info(
                "Não foi possível identificar a versão instalada."
            )
            return

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Desinstalar versão"
        )

        dialog.format_secondary_text(
            f"Você deseja desinstalar a versão "
            f"{self.installed_version}?\n\n"
            "Somente a versão mais recente poderá ser "
            "desinstalada.\n\n"
            "Essa operação pode remover componentes "
            "instalados por essa versão."
        )

        response = dialog.run()
        dialog.destroy()

        if response != Gtk.ResponseType.YES:
            return

        self.start_operation(
            "Desinstalando versão...",
            ["--uninstall"],
            "uninstall"
        )

    # --------------------------------------------------
    # VERSION SELECTION
    # --------------------------------------------------

    def choose_version(self):

        dialog = Gtk.Dialog(
            title="Selecionar atualização",
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL
        )

        dialog.add_button(
            "Cancelar",
            Gtk.ResponseType.CANCEL
        )

        dialog.add_button(
            "Continuar",
            Gtk.ResponseType.OK
        )

        content = dialog.get_content_area()

        label = Gtk.Label(
            label="Selecione a versão que deseja instalar:"
        )

        label.set_margin_top(12)
        label.set_margin_bottom(8)

        content.pack_start(
            label,
            False,
            False,
            0
        )

        combo = Gtk.ComboBoxText()

        for version in self.available_versions:
            combo.append_text(version)

        combo.set_active(0)

        content.pack_start(
            combo,
            False,
            False,
            8
        )

        dialog.show_all()

        response = dialog.run()

        selected = None

        if response == Gtk.ResponseType.OK:
            selected = combo.get_active_text()

        dialog.destroy()

        return selected

    # --------------------------------------------------
    # OPERATION
    # --------------------------------------------------

    def start_operation(self, status, arguments, operation):

        if self.busy:
            return

        self.busy = True

        self.set_action_buttons(False)

        self.status_label.set_text(status)

        self.set_results(
            "Aguarde enquanto a operação é executada..."
        )

        thread = threading.Thread(
            target=self.operation_worker,
            args=(arguments, operation),
            daemon=True
        )

        thread.start()

    def operation_worker(self, arguments, operation):

        try:

            result = subprocess.run(
                [
                    sys.executable,
                    UPDATER_PATH
                ] + arguments,
                capture_output=True,
                text=True,
                timeout=1200
            )

            output = result.stdout or ""

            if result.stderr:
                output += "\n\nMensagens adicionais:\n"
                output += result.stderr

            success = result.returncode == 0

            GLib.idle_add(
                self.operation_finished,
                success,
                output,
                operation
            )

        except subprocess.TimeoutExpired:

            GLib.idle_add(
                self.operation_finished,
                False,
                "A operação ultrapassou o tempo limite.",
                operation
            )

        except Exception as error:

            GLib.idle_add(
                self.operation_finished,
                False,
                str(error),
                operation
            )

    # --------------------------------------------------
    # OPERATION FINISHED
    # --------------------------------------------------

    def operation_finished(self, success, output, operation):

        self.busy = False

        self.set_results(
            output or "A operação terminou sem mensagens."
        )

        if success:

            self.status_label.set_text(
                "Operação concluída com sucesso."
            )

            if operation in ("install", "uninstall"):
                self.available_versions = []
                self.installed_version = None

                self.set_results(
                    output
                    + "\n\nVerifique novamente para atualizar "
                    "as informações das versões."
                )

        else:

            self.status_label.set_text(
                "A operação encontrou um problema."
            )

        self.set_action_buttons(True)

        return False

    # --------------------------------------------------
    # RESULTS
    # --------------------------------------------------

    def set_results(self, text):

        buffer = self.results_view.get_buffer()
        buffer.set_text(str(text))

    # --------------------------------------------------
    # DIALOGS
    # --------------------------------------------------

    def show_error(self, message):

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text="Erro no TediOS Update"
        )

        dialog.format_secondary_text(message)
        dialog.run()
        dialog.destroy()

    def show_info(self, message):

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.CLOSE,
            text="TediOS Update"
        )

        dialog.format_secondary_text(message)
        dialog.run()
        dialog.destroy()


# ------------------------------------------------------
# RUN APPLICATION
# ------------------------------------------------------

if __name__ == "__main__":

    app = TediOSUpdate()
    app.run(None)
