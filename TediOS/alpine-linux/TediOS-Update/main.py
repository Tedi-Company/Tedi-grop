#!/usr/bin/env python3

# TediOS Update
# Version: 1.0
# Python 3 + GTK 3
# Desktop environment: XFCE4

import gi
import subprocess
import threading
import os

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk

APP_NAME = "TediOS Update"
APP_VERSION = "1.0"

UPDATER_PATH = "/opt/tedios-update/updater.sh"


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

    # ----------------------------------------------
    # APPLICATION START
    # ----------------------------------------------

    def do_activate(self):
        if self.window:
            self.window.present()
            return

        self.create_window()
        self.window.show_all()

    # ----------------------------------------------
    # MAIN WINDOW
    # ----------------------------------------------

    def create_window(self):

        self.window = Gtk.ApplicationWindow(
            application=self,
            title=APP_NAME
        )

        self.window.set_default_size(650, 460)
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

        # DIVIDER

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
            label="Resultado da verificação"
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

        # BUTTONS

        button_box = Gtk.Box(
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

        button_box.pack_start(
            self.check_button,
            True,
            True,
            0
        )

        close_button = Gtk.Button(
            label="Fechar"
        )

        close_button.connect(
            "clicked",
            lambda button: self.quit()
        )

        button_box.pack_start(
            close_button,
            False,
            False,
            0
        )

        main_box.pack_start(
            button_box,
            False,
            False,
            5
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

    # ----------------------------------------------
    # CHECK UPDATES
    # ----------------------------------------------

    def on_check_updates(self, button):

        if not os.path.isfile(UPDATER_PATH):
            self.show_error(
                "O arquivo updater.sh não foi encontrado."
            )
            return

        self.check_button.set_sensitive(False)

        self.status_label.set_text(
            "Verificando atualizações..."
        )

        self.set_results(
            "Aguarde enquanto o TediOS Update verifica "
            "os repositórios e o servidor do TediOS."
        )

        thread = threading.Thread(
            target=self.check_updates_worker,
            daemon=True
        )

        thread.start()

    def check_updates_worker(self):

        try:
            result = subprocess.run(
                ["/bin/sh", UPDATER_PATH, "--check"],
                capture_output=True,
                text=True,
                timeout=180
            )

            output = result.stdout

            if result.stderr:
                output += "\n\nMensagens adicionais:\n"
                output += result.stderr

            if result.returncode != 0:
                GLib.idle_add(
                    self.check_finished,
                    False,
                    output or "Não foi possível verificar atualizações."
                )
                return

            GLib.idle_add(
                self.check_finished,
                True,
                output
            )

        except subprocess.TimeoutExpired:
            GLib.idle_add(
                self.check_finished,
                False,
                "A verificação demorou demais. Tente novamente."
            )

        except Exception as error:
            GLib.idle_add(
                self.check_finished,
                False,
                str(error)
            )

    def check_finished(self, success, output):

        self.check_button.set_sensitive(True)

        if success:
            self.status_label.set_text(
                "Verificação concluída."
            )
        else:
            self.status_label.set_text(
                "A verificação encontrou um problema."
            )

        self.set_results(output)

        return False

    # ----------------------------------------------
    # RESULTS
    # ----------------------------------------------

    def set_results(self, text):

        buffer = self.results_view.get_buffer()
        buffer.set_text(text)

    # ----------------------------------------------
    # ERROR DIALOG
    # ----------------------------------------------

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


# ----------------------------------------------
# RUN APPLICATION
# ----------------------------------------------

if __name__ == "__main__":

    app = TediOSUpdate()
    app.run(None)
```
