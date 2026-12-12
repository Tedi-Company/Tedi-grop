#!/usr/bin/env python3

# TediOS Update
# Version Manager
# Version: 3.0

import os
import sys
import json
import hashlib
import tempfile
import subprocess
import urllib.request
import urllib.error
import re

from pathlib import Path


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

TEDIOS_REPOSITORY = "Tedi-Company/Tedi-grop"
TEDIOS_BRANCH = "main"

RAW_URL = (
    f"https://raw.githubusercontent.com/"
    f"{TEDIOS_REPOSITORY}/{TEDIOS_BRANCH}/TediOS/alpine-linux"
)

VERSIONS_URL = f"{RAW_URL}/versions.json"

VERSION_FILE = Path("/etc/tedios/version.json")

HISTORY_FILE = Path(
    "/var/lib/tedios-update/installed_versions.json"
)

TEMP_DIR = Path("/tmp/tedios-update")

APP_DIR = Path("/opt/tedios-update")


class UpdateManager:

    def __init__(self):
        self.alpine_updates = []
        self.errors = []
        self.catalog = None

    # --------------------------------------------------
    # JSON HELPERS
    # --------------------------------------------------

    def read_json(self, path):

        try:
            with open(path, "r", encoding="utf-8") as file:
                return json.load(file)

        except (OSError, json.JSONDecodeError):
            return None

    def write_json(self, path, data):

        path = Path(path)

        try:
            path.parent.mkdir(parents=True, exist_ok=True)

            temporary = path.with_name(path.name + ".tmp")

            with open(temporary, "w", encoding="utf-8") as file:
                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

                file.flush()
                os.fsync(file.fileno())

            os.replace(temporary, path)

            return True

        except OSError as error:
            self.errors.append(str(error))
            return False

    # --------------------------------------------------
    # VERSION HELPERS
    # --------------------------------------------------

    def parse_version(self, version):

        if not isinstance(version, str):
            raise ValueError("Versão inválida.")

        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise ValueError(
                f"Formato de versão inválido: {version}"
            )

        return tuple(
            int(part) for part in version.split(".")
        )

    def get_installed_version(self):

        data = self.read_json(VERSION_FILE)

        if not isinstance(data, dict):
            return None

        version = data.get("version")

        try:
            self.parse_version(version)
            return version

        except ValueError:
            return None

    def get_installed_history(self):

        data = self.read_json(HISTORY_FILE)

        if (
            isinstance(data, dict)
            and isinstance(data.get("versions"), list)
        ):
            return data

        current = self.get_installed_version()

        if current:
            return {
                "versions": [
                    {
                        "version": current
                    }
                ]
            }

        return {
            "versions": []
        }

    def initialize_history(self):

        history = self.get_installed_history()

        if not history["versions"]:
            current = self.get_installed_version()

            if current:
                history["versions"].append({
                    "version": current
                })

        if not self.write_json(HISTORY_FILE, history):
            return None

        return history

    # --------------------------------------------------
    # DOWNLOAD
    # --------------------------------------------------

    def download_json(self, url):

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "TediOS-Update/3.0"
            }
        )

        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:

            return json.loads(
                response.read().decode("utf-8")
            )

    def download_file(self, url, destination):

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "TediOS-Update/3.0"
            }
        )

        with urllib.request.urlopen(
            request,
            timeout=60
        ) as response:

            content = response.read()

        with open(destination, "wb") as file:
            file.write(content)

        return hashlib.sha256(content).hexdigest()

    # --------------------------------------------------
    # VERSION CATALOG
    # --------------------------------------------------

    def load_catalog(self):

        try:
            catalog = self.download_json(VERSIONS_URL)

            if not isinstance(catalog, dict):
                raise ValueError("Catálogo inválido.")

            versions = catalog.get("versions")

            if not isinstance(versions, list):
                raise ValueError(
                    "O catálogo não contém versões."
                )

            if not versions:
                raise ValueError(
                    "O catálogo está vazio."
                )

            seen = set()

            for item in versions:

                if not isinstance(item, dict):
                    raise ValueError("Entrada de versão inválida.")

                version = item.get("version")
                version_tuple = self.parse_version(version)

                if version in seen:
                    raise ValueError(
                        f"Versão duplicada: {version}"
                    )

                seen.add(version)

                version_type = item.get("type")

                if version_type == "initial":

                    if version_tuple != (1, 0, 0):
                        raise ValueError(
                            "A versão inicial deve ser 1.0.0."
                        )

                elif version_type == "update":

                    if not isinstance(item.get("update"), str):
                        raise ValueError(
                            f"update.sh ausente: {version}"
                        )

                else:
                    raise ValueError(
                        f"Tipo de versão inválido: {version}"
                    )

                if not isinstance(item.get("uninstall"), str):
                    raise ValueError(
                        f"uninstall.sh ausente: {version}"
                    )

            versions.sort(
                key=lambda item: self.parse_version(
                    item["version"]
                )
            )

            initial_versions = [
                item for item in versions
                if item.get("type") == "initial"
            ]

            if len(initial_versions) != 1:
                raise ValueError(
                    "O catálogo deve ter exatamente uma versão inicial."
                )

            if versions[0].get("type") != "initial":
                raise ValueError(
                    "A versão inicial deve ser a primeira."
                )

            latest = catalog.get("latest")

            if latest != versions[-1]["version"]:
                raise ValueError(
                    "O campo latest não corresponde à última versão."
                )

            catalog["versions"] = versions
            self.catalog = catalog

            return catalog

        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            TimeoutError,
            ValueError,
            json.JSONDecodeError
        ) as error:

            self.errors.append(
                f"Erro ao consultar versões: {error}"
            )

            return None

    # --------------------------------------------------
    # ALPINE LINUX
    # --------------------------------------------------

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

    # --------------------------------------------------
    # UPDATE CHECK
    # --------------------------------------------------

    def check_tedios(self):

        catalog = self.load_catalog()

        if not catalog:
            return None

        installed = self.get_installed_version()

        if not installed:
            self.errors.append(
                "Não foi possível identificar a versão instalada."
            )
            return None

        versions = catalog["versions"]

        available = [
            item for item in versions
            if self.parse_version(item["version"])
            > self.parse_version(installed)
        ]

        return {
            "installed": installed,
            "latest": catalog["latest"],
            "available": available,
            "has_update": bool(available)
        }

    def check_all(self):

        self.errors = []

        alpine = self.check_alpine()
        tedios = self.check_tedios()

        return {
            "alpine": alpine,
            "tedios": tedios,
            "errors": self.errors,
            "has_updates": bool(alpine) or bool(
                tedios and tedios["has_update"]
            )
        }

    # --------------------------------------------------
    # ROOT PERMISSIONS
    # --------------------------------------------------

    def run_as_root(self, action, version=None):

        if os.geteuid() == 0:
            return self._execute_action(action, version)

        command = [
            "pkexec",
            sys.executable,
            os.path.abspath(__file__),
            action
        ]

        if version:
            command.append(version)

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=1200
            )

            try:
                data = json.loads(result.stdout)
            except json.JSONDecodeError:
                data = {
                    "success": False,
                    "output": result.stdout,
                    "errors": result.stderr or (
                        "Resposta inválida do processo administrativo."
                    )
                }

            if result.returncode != 0:
                data["success"] = False

            return data

        except (OSError, subprocess.TimeoutExpired) as error:

            return {
                "success": False,
                "output": "",
                "errors": str(error)
            }

    # --------------------------------------------------
    # SCRIPT VALIDATION
    # --------------------------------------------------

    def get_script_url(self, relative_path):

        if not isinstance(relative_path, str):
            raise ValueError("Caminho de script inválido.")

        if "\\" in relative_path:
            raise ValueError("Caminho inválido.")

        if relative_path.startswith("/"):
            raise ValueError("Caminho absoluto não permitido.")

        parts = relative_path.split("/")

        if (
            len(parts) != 3
            or parts[0] != "versions-TEDIOS"
            or any(part in ("", ".", "..") for part in parts)
            or not parts[-1].endswith(".sh")
        ):
            raise ValueError(
                "Caminho fora da pasta de versões."
            )

        return f"{RAW_URL}/{relative_path}"

    # --------------------------------------------------
    # EXECUTE VERSION SCRIPT
    # --------------------------------------------------

    def execute_version_script(self, relative_path, checksum=None):

        TEMP_DIR.mkdir(parents=True, exist_ok=True)

        script_path = None

        try:
            url = self.get_script_url(relative_path)

            descriptor, temporary_path = tempfile.mkstemp(
                suffix=".sh",
                dir=TEMP_DIR
            )

            os.close(descriptor)

            script_path = Path(temporary_path)

            downloaded_hash = self.download_file(
                url,
                script_path
            )

            if checksum:
                if (
                    not isinstance(checksum, str)
                    or not re.fullmatch(r"[a-fA-F0-9]{64}", checksum)
                    or downloaded_hash.lower() != checksum.lower()
                ):
                    raise ValueError(
                        "A verificação SHA-256 falhou."
                    )

            result = subprocess.run(
                ["/bin/sh", str(script_path)],
                capture_output=True,
                text=True,
                timeout=900
            )

            return {
                "success": result.returncode == 0,
                "output": result.stdout,
                "errors": result.stderr
            }

        except (
            OSError,
            urllib.error.URLError,
            urllib.error.HTTPError,
            ValueError,
            subprocess.TimeoutExpired
        ) as error:

            return {
                "success": False,
                "output": "",
                "errors": str(error)
            }

        finally:

            if script_path and script_path.exists():
                script_path.unlink()

    # --------------------------------------------------
    # INSTALL VERSION
    # --------------------------------------------------

    def install_version(self, version):

        return self.run_as_root(
            "--install",
            version
        )

    def _install_version(self, version):

        self.errors = []

        catalog = self.load_catalog()

        if not catalog:
            return {
                "success": False,
                "errors": "Não foi possível carregar o catálogo."
            }

        installed = self.get_installed_version()

        if not installed:
            return {
                "success": False,
                "errors": "Versão instalada não encontrada."
            }

        history = self.initialize_history()

        if history is None:
            return {
                "success": False,
                "errors": "Não foi possível inicializar o histórico."
            }

        versions = catalog["versions"]

        try:
            current_index = next(
                index for index, item in enumerate(versions)
                if item["version"] == installed
            )

        except StopIteration:
            return {
                "success": False,
                "errors": "A versão instalada não está no catálogo."
            }

        if current_index + 1 >= len(versions):
            return {
                "success": False,
                "errors": "Não existem versões posteriores."
            }

        target = versions[current_index + 1]

        if target["version"] != version:
            return {
                "success": False,
                "errors": "A atualização deve seguir a ordem das versões."
            }

        if target["type"] != "update":
            return {
                "success": False,
                "errors": "A versão selecionada não é uma atualização."
            }

        result = self.execute_version_script(
            target["update"],
            target.get("sha256")
        )

        if not result["success"]:
            return result

        version_data = {
            "name": "TediOS",
            "version": version,
            "channel": catalog.get("channel", "stable")
        }

        if not self.write_json(VERSION_FILE, version_data):
            return {
                "success": False,
                "errors": (
                    "O script terminou, mas não foi possível "
                    "registrar a nova versão. Verifique o sistema."
                )
            }

        history["versions"].append({
            "version": version
        })

        if not self.write_json(HISTORY_FILE, history):
            return {
                "success": False,
                "errors": (
                    "A versão foi instalada, mas não foi possível "
                    "salvar o histórico."
                )
            }

        return {
            "success": True,
            "output": f"TediOS atualizado para {version}."
        }

    # --------------------------------------------------
    # UNINSTALL VERSION
    # --------------------------------------------------

    def uninstall_version(self, version):

        return self.run_as_root(
            "--uninstall",
            version
        )

    def _uninstall_version(self, version):

        self.errors = []

        catalog = self.load_catalog()

        if not catalog:
            return {
                "success": False,
                "errors": "Não foi possível carregar o catálogo."
            }

        history = self.initialize_history()

        if history is None:
            return {
                "success": False,
                "errors": "Não foi possível carregar o histórico."
            }

        installed_versions = history["versions"]

        if not installed_versions:
            return {
                "success": False,
                "errors": "Não existem versões instaladas."
            }

        latest = installed_versions[-1]["version"]

        if version != latest:
            return {
                "success": False,
                "errors": (
                    "Somente a versão mais recente pode ser desinstalada."
                )
            }

        entry = next(
            (
                item for item in catalog["versions"]
                if item["version"] == version
            ),
            None
        )

        if not entry:
            return {
                "success": False,
                "errors": "Versão não encontrada no catálogo."
            }

        result = self.execute_version_script(
            entry["uninstall"],
            entry.get("uninstall_sha256")
        )

        if not result["success"]:
            return result

        remaining = installed_versions[:-1]

        if remaining:

            previous = remaining[-1]["version"]

            version_data = {
                "name": "TediOS",
                "version": previous,
                "channel": catalog.get("channel", "stable")
            }

            if not self.write_json(VERSION_FILE, version_data):
                return {
                    "success": False,
                    "errors": (
                        "A desinstalação ocorreu, mas não foi possível "
                        "restaurar o registro da versão anterior."
                    )
                }

        else:

            try:
                VERSION_FILE.unlink(missing_ok=True)

            except OSError as error:
                return {
                    "success": False,
                    "errors": str(error)
                }

        history["versions"] = remaining

        if not self.write_json(HISTORY_FILE, history):
            return {
                "success": False,
                "errors": (
                    "A desinstalação ocorreu, mas não foi possível "
                    "atualizar o histórico."
                )
            }

        return {
            "success": True,
            "output": f"Versão {version} desinstalada."
        }

    # --------------------------------------------------
    # INTERNAL ACTION
    # --------------------------------------------------

    def _execute_action(self, action, version):

        if os.geteuid() != 0:
            return {
                "success": False,
                "errors": "Esta operação exige permissões administrativas."
            }

        if action == "--install":
            return self._install_version(version)

        if action == "--uninstall":
            return self._uninstall_version(version)

        return {
            "success": False,
            "errors": "Ação desconhecida."
        }

    # --------------------------------------------------
    # UPDATE SUMMARY
    # --------------------------------------------------

    def get_update_summary(self):

        result = self.check_all()
        tedios = result["tedios"]

        return {
            "total_alpine": len(result["alpine"]),
            "installed_version": (
                tedios["installed"] if tedios else None
            ),
            "latest_version": (
                tedios["latest"] if tedios else None
            ),
            "available_versions": (
                tedios["available"] if tedios else []
            ),
            "tedios_available": bool(
                tedios and tedios["has_update"]
            ),
            "alpine_packages": result["alpine"],
            "errors": result["errors"],
            "has_updates": result["has_updates"]
        }


# --------------------------------------------------
# COMMAND LINE
# --------------------------------------------------

if __name__ == "__main__":

    manager = UpdateManager()

    if len(sys.argv) >= 2 and sys.argv[1] in (
        "--install",
        "--uninstall"
    ):

        if len(sys.argv) != 3:
            print(json.dumps({
                "success": False,
                "errors": "É necessário informar uma versão."
            }))
            sys.exit(1)

        result = manager._execute_action(
            sys.argv[1],
            sys.argv[2]
        )

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        sys.exit(0 if result["success"] else 1)

    print("TediOS Update - Version Manager")
    print("--------------------------------")

    print(json.dumps(
        manager.get_update_summary(),
        indent=4,
        ensure_ascii=False
    ))
    
