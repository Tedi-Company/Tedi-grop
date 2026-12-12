#!/usr/bin/env python3

# TediOS Update
# Update Controller
# Version: 1.0

import subprocess
import os
import json
import urllib.request
import urllib.error


UPDATER_PATH = "/opt/tedios-update/updater.sh"

TEDIOS_REPOSITORY = "Tedi-Company/Tedi-grop"
TEDIOS_BRANCH = "main"

API_URL = (
    f"https://api.github.com/repos/"
    f"{TEDIOS_REPOSITORY}/commits/{TEDIOS_BRANCH}"
)


class UpdateManager:

    def __init__(self):
        self.alpine_updates = []
        self.tedios_update = None
        self.errors = []

    # ------------------------------------------
    # CHECK ALPINE UPDATES
    # ------------------------------------------

    def check_alpine(self):

        try:
            result = subprocess.run(
                ["apk", "list", "--upgradable"],
                capture_output=True,
                text=True,
                timeout=60
            )

            if result.returncode != 0:
                self.errors.append(
                    "Não foi possível verificar o Alpine Linux."
                )
                return []

            self.alpine_updates = [
                line.strip()
                for line in result.stdout.splitlines()
                if line.strip()
            ]

            return self.alpine_updates

        except (OSError, subprocess.TimeoutExpired) as error:
            self.errors.append(str(error))
            return []

    # ------------------------------------------
    # CHECK TEDIOS UPDATE
    # ------------------------------------------

    def check_tedios(self):

        try:
            request = urllib.request.Request(
                API_URL,
                headers={
                    "User-Agent": "TediOS-Update"
                }
            )

            with urllib.request.urlopen(
                request,
                timeout=15
            ) as response:

                data = json.loads(
                    response.read().decode("utf-8")
                )

            latest_commit = data.get("sha")

            if not latest_commit:
                raise ValueError(
                    "O servidor não retornou uma versão válida."
                )

            self.tedios_update = latest_commit

            return latest_commit

        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            TimeoutError,
            ValueError,
            json.JSONDecodeError
        ) as error:

            self.errors.append(
                f"Erro ao verificar TediOS: {error}"
            )

            return None

    # ------------------------------------------
    # CHECK ALL UPDATES
    # ------------------------------------------

    def check_all(self):

        self.alpine_updates = []
        self.tedios_update = None
        self.errors = []

        alpine = self.check_alpine()
        tedios = self.check_tedios()

        return {
            "alpine": alpine,
            "tedios": tedios,
            "errors": self.errors,
            "has_updates": bool(alpine or tedios)
        }

    # ------------------------------------------
    # RUN UPDATE CHECK SCRIPT
    # ------------------------------------------

    def run_check_script(self):

        if not os.path.isfile(UPDATER_PATH):
            return {
                "success": False,
                "output": "updater.sh não encontrado."
            }

        try:
            result = subprocess.run(
                ["/bin/sh", UPDATER_PATH, "--check"],
                capture_output=True,
                text=True,
                timeout=180
            )

            return {
                "success": result.returncode == 0,
                "output": result.stdout,
                "errors": result.stderr
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "output": "Tempo limite de verificação excedido."
            }

        except OSError as error:
            return {
                "success": False,
                "output": str(error)
            }

    # ------------------------------------------
    # UPDATE INFORMATION
    # ------------------------------------------

    def get_update_summary(self):

        result = self.check_all()

        return {
            "total_alpine": len(result["alpine"]),
            "tedios_available": result["tedios"] is not None,
            "alpine_packages": result["alpine"],
            "tedios_commit": result["tedios"],
            "errors": result["errors"],
            "has_updates": result["has_updates"]
        }


# ------------------------------------------
# COMMAND LINE TEST
# ------------------------------------------

if __name__ == "__main__":

    manager = UpdateManager()

    print("TediOS Update - Update Manager")
    print("--------------------------------")

    result = manager.get_update_summary()

    print(json.dumps(
        result,
        indent=4,
        ensure_ascii=False
    ))
