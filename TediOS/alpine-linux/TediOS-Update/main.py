#!/usr/bin/env python3

# TediOS Update
# Version: 3.0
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
APP_VERSION = "3.0"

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
        self.latest_version = None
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

        self.set_action_buttons()

    # --------------------------------------------------
    # MAIN WINDOW
    # --------------------------------------------------

    def create_window(self):

        self.window = Gtk.ApplicationWindow(
            application=self,
            title=APP_NAME
        )

        self.window.set_default_size(720, 520)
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
            "<span size='xx-large' weight='bold'>"
            "TediOS Update"
            "</span>"
        )

        header.set_halign(Gtk.Align.START)

        main_box.pack_start(
            header,
            False,
            False,
            0
        )

        subtitle = Gtk.Label(
            label="Gerenciador de atualizações do TediOS"
        )

        subtitle.set_halign(Gtk.Align.START)

        main_box.pack_start(
            subtitle,
            False,
            False,
            0
        )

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
        self.results_view.set_wrap_mode(
            Gtk.WrapMode.WORD_CHAR
        )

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

    def set_action_buttons(self):

        if self.busy:
            self.check_button.set_sensitive(False)
            self.install_button.set_sensitive(False)
            self.uninstall_button.set_sensitive(False)
            return

        self.check_button.set_sensitive(True)

        self.install_button.set_sensitive(
            bool(self.available_versions)
        )

        self.uninstall_button.set_sensitive(
            self.installed_version is not None
        )

    # --------------------------------------------------
    # CHECK UPDATES
    # --------------------------------------------------

    def on_check_updates(self, button):

        if self.busy:
            return

        if not os.path.isfile(UPDATER_PATH):
            self.show_error(
                "O arquivo updater.py não foi encontrado:\n"
                + UPDATER_PATH
            )
            return

        # A verificação não recebe argumentos.
        self.start_operation(
            "Verificando atualizações...",
            [],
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
                "Nenhuma atualização disponível.\n\n"
                "Verifique novamente antes de continuar."
            )
            return

        # O updater exige instalações sequenciais.
        # Portanto, somente a próxima versão pode ser instalada.
        version = self.available_versions[0]["version"]

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Confirmar atualização"
        )

        dialog.format_secondary_text(
            f"Versão instalada: {self.installed_version}\n"
            f"Nova versão: {version}\n\n"
            "O TediOS Update irá baixar e executar "
            "o script de atualização dessa versão.\n\n"
            "Deseja continuar?"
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

        version = self.installed_version

        dialog = Gtk.MessageDialog(
            transient_for=self.window,
            flags=Gtk.DialogFlags.MODAL,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.YES_NO,
            text="Confirmar desinstalação"
        )

        dialog.format_secondary_text(
            f"Você deseja desinstalar a versão {version}?\n\n"
            "Somente a versão mais recente pode ser "
            "desinstalada.\n\n"
            "Os componentes instalados por essa versão "
            "poderão ser removidos.\n\n"
            "Deseja continuar?"
        )

        response = dialog.run()
        dialog.destroy()

        if response != Gtk.ResponseType.YES:
            return

        self.start_operation(
            f"Desinstalando TediOS {version}...",
            ["--uninstall", version],
            "uninstall"
        )

    # --------------------------------------------------
    # OPERATION
    # --------------------------------------------------

    def start_operation(self, status, arguments, operation):

        if self.busy:
            return

        self.busy = True
        self.set_action_buttons()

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

    # --------------------------------------------------
    # JSON OUTPUT
    # --------------------------------------------------

    def extract_json(self, output):

        # A verificação imprime um cabeçalho antes do JSON.
        # Procuramos o início do objeto JSON.

        start = output.find("{")

        if start == -1:
            raise ValueError(
                "O gerenciador não retornou dados JSON."
            )

        return json.loads(output[start:])

    # --------------------------------------------------
    # WORKER
    # --------------------------------------------------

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

            stdout = result.stdout or ""
            stderr = result.stderr or ""

            if operation == "check":

                data = self.extract_json(stdout)

                success = not bool(data.get("errors"))

                output = self.format_check_result(data)

            else:

                data = self.extract_json(stdout)

                success = (
                    result.returncode == 0
                    and data.get("success") is True
                )

                output = data.get("output", "")

                errors = data.get("errors", "")

                if errors:
                    output += "\n\nErros:\n" + str(errors)

            if stderr:
                output += "\n\nMensagens adicionais:\n" + stderr

            GLib.idle_add(
                self.operation_finished,
                success,
                output,
                operation,
                data
            )

        except subprocess.TimeoutExpired:

            GLib.idle_add(
                self.operation_finished,
                False,
                "A operação ultrapassou o tempo limite.",
                operation,
                None
            )

        except Exception as error:

            GLib.idle_add(
                self.operation_finished,
                False,
                str(error),
                operation,
                None
            )

    # --------------------------------------------------
    # FORMAT CHECK RESULT
    # --------------------------------------------------

    def format_check_result(self, data):

        self.installed_version = data.get(
            "installed_version"
        )

        self.latest_version = data.get(
            "latest_version"
        )

        self.available_versions = data.get(
            "available_versions",
            []
        )

        lines = []

        lines.append("VERIFICAÇÃO CONCLUÍDA")
        lines.append("=" * 40)

        lines.append(
            f"Versão instalada: "
            f"{self.installed_version or 'Desconhecida'}"
        )

        lines.append(
            f"Última versão disponível: "
            f"{self.latest_version or 'Desconhecida'}"
        )

        lines.append("")

        if self.available_versions:

            lines.append("ATUALIZAÇÕES DO TEDIOS:")

            for item in self.available_versions:

                version = item.get("version", "Desconhecida")

                lines.append(f"  - TediOS {version}")

            lines.append("")
            lines.append(
                "A instalação deve seguir a ordem das versões."
            )

            lines.append(
                "A próxima versão será instalada primeiro."
            )

        else:

            lines.append(
                "O TediOS já está atualizado."
            )

        lines.append("")
        lines.append("ATUALIZAÇÕES DO ALPINE LINUX:")

        packages = data.get(
            "alpine_packages",
            []
        )

        if packages:

            lines.extend(packages)

        else:

            lines.append(
                "Nenhuma atualização de pacote encontrada."
            )

        lines.append("")
        lines.append("RESUMO:")

        lines.append(
            f"Pacotes Alpine: {data.get('total_alpine', 0)}"
        )

        lines.append(
            f"Atualizações TediOS: "
            f"{len(self.available_versions)}"
        )

        errors = data.get("errors", [])

        if errors:

            lines.append("")
            lines.append("AVISOS E ERROS:")

            for error in errors:
                lines.append(f"- {error}")

        return "\n".join(lines)

    # --------------------------------------------------
    # OPERATION FINISHED
    # --------------------------------------------------

    def operation_finished(
        self,
        success,
        output,
        operation,
        data
    ):

        self.busy = False

        self.set_results(
            output or "A operação terminou sem mensagens."
        )

        if success:

            if operation == "check":

                self.status_label.set_text(
                    "Verificação concluída."
                )

            else:

                self.status_label.set_text(
                    "Operação concluída com sucesso."
                )

                # Atualiza as informações depois de instalar
                # ou desinstalar uma versão.
                self.available_versions = []
                self.installed_version = None
                self.latest_version = None

                self.set_action_buttons()

                GLib.idle_add(
                    self.refresh_after_operation
                )

                return False

        else:

            self.status_label.set_text(
                "A operação encontrou um problema."
            )

        self.set_action_buttons()

        return False

    # --------------------------------------------------
    # REFRESH AFTER INSTALL / UNINSTALL
    # --------------------------------------------------

    def refresh_after_operation(self):

        self.on_check_updates(None)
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
