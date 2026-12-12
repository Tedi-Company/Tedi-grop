```python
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

MAX_JSON_SIZE = 1024 * 1024
MAX_SCRIPT_SIZE = 5 * 1024 * 1024

VERSION_PATTERN = re.compile(r"\d+\.\d+\.\d+")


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

        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return None

    def write_json(self, path, data):

        path = Path(path)
        temporary = None

        try:
            path.parent.mkdir(parents=True, exist_ok=True)

            descriptor, temporary_path = tempfile.mkstemp(
                prefix=path.name + ".",
                suffix=".tmp",
                dir=path.parent
            )

            temporary = Path(temporary_path)

            with os.fdopen(
                descriptor,
                "w",
                encoding="utf-8"
            ) as file:

                json.dump(
                    data,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

                file.write("\n")
                file.flush()
                os.fsync(file.fileno())

            os.replace(temporary, path)

            return True

        except (OSError, TypeError, ValueError) as error:

            self.errors.append(str(error))
            return False

        finally:

            if temporary and temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass

    # --------------------------------------------------
    # VERSION HELPERS
    # --------------------------------------------------

    def parse_version(self, version):

        if not isinstance(version, str):
            raise ValueError("Versão inválida.")

        if not VERSION_PATTERN.fullmatch(version):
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

            versions = data["versions"]
            seen = set()

            try:
                for item in versions:

                    if not isinstance(item, dict):
                        raise ValueError()

                    version = item.get("version")
                    self.parse_version(version)

                    if version in seen:
                        raise ValueError()

                    seen.add(version)

                return data

            except (ValueError, TypeError):
                pass

        current = self.get_installed_version()

        if current:
            return {
                "versions": [
                    {"version": current}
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

    def download_content(self, url, maximum_size, timeout):

        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": "TediOS-Update/3.0"
            }
        )

        with urllib.request.urlopen(
            request,
            timeout=timeout
        ) as response:

            content = response.read(maximum_size + 1)

        if len(content) > maximum_size:
            raise ValueError(
                "O arquivo baixado excede o tamanho permitido."
            )

        return content

    def download_json(self, url):

        content = self.download_content(
            url,
            MAX_JSON_SIZE,
            30
        )

        return json.loads(
            content.decode("utf-8")
        )

    def download_file(self, url, destination):

        content = self.download_content(
            url,
            MAX_SCRIPT_SIZE,
            60
        )

        with open(destination, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())

        return hashlib.sha256(content).hexdigest()

    # --------------------------------------------------
    # CHECKSUM VALIDATION
    # --------------------------------------------------

    def validate_checksum(self, checksum):

        if checksum is None:
            return

        if (
            not isinstance(checksum, str)
            or not re.fullmatch(
                r"[a-fA-F0-9]{64}",
                checksum
            )
        ):
            raise ValueError(
                "Checksum SHA-256 inválido no catálogo."
            )

    # --------------------------------------------------
    # VERSION CATALOG
    # --------------------------------------------------

    def load_catalog(self):

        try:

            catalog = self.download_json(VERSIONS_URL)

            if not isinstance(catalog, dict):
                raise ValueError("Catálogo inválido.")

            versions = catalog.get("versions")

            if not isinstance(versions, list) or not versions:
                raise ValueError(
                    "O catálogo não contém versões válidas."
                )

            seen = set()

            for item in versions:

                if not isinstance(item, dict):
                    raise ValueError(
                        "Entrada de versão inválida."
                    )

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

                    if "update" in item:
                        raise ValueError(
                            "A versão inicial não deve possuir update.sh."
                        )

                elif version_type == "update":

                    if not isinstance(item.get("update"), str):
                        raise ValueError(
                            f"update.sh ausente: {version}"
                        )

                    self.validate_checksum(
                        item.get(
                            "update_sha256",
                            item.get("sha256")
                        )
                    )

                else:
                    raise ValueError(
                        f"Tipo de versão inválido: {version}"
                    )

                if not isinstance(item.get("uninstall"), str):
                    raise ValueError(
                        f"uninstall.sh ausente: {version}"
                    )

                self.validate_checksum(
                    item.get("uninstall_sha256")
                )

                expected_uninstall = (
                    f"versions-TEDIOS/{version}/uninstall.sh"
                )

                if item["uninstall"] != expected_uninstall:
                    raise ValueError(
                        f"Caminho de desinstalação inválido: {version}"
                    )

                if version_type == "update":

                    expected_update = (
                        f"versions-TEDIOS/{version}/update.sh"
                    )

                    if item["update"] != expected_update:
                        raise ValueError(
                            f"Caminho de atualização inválido: {version}"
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

            self.parse_version(latest)

            catalog["versions"] = versions
            self.catalog = catalog

            return catalog

        except (
            urllib.error.URLError,
            urllib.error.HTTPError,
            TimeoutError,
            OSError,
            ValueError,
            json.JSONDecodeError,
            UnicodeDecodeError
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
            "has_updates": (
                bool(alpine)
                or bool(tedios and tedios["has_update"])
            )
        }

    # --------------------------------------------------
    # ROOT PERMISSIONS
    # --------------------------------------------------

    def run_as_root(self, action, version=None):

        if action not in ("--install", "--uninstall"):

            return {
                "success": False,
                "errors": "Ação administrativa inválida."
            }

        try:
            self.parse_version(version)

        except ValueError as error:

            return {
                "success": False,
                "errors": str(error)
            }

        if os.geteuid() == 0:
            return self._execute_action(action, version)

        pkexec = "/usr/bin/pkexec"

        if not Path(pkexec).is_file():

            return {
                "success": False,
                "errors": (
                    "pkexec não está instalado. "
                    "Não foi possível solicitar autorização administrativa."
                )
            }

        command = [
            pkexec,
            sys.executable,
            os.path.abspath(__file__),
            action,
            version
        ]

        try:

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=1200
            )

            try:
                data = json.loads(result.stdout)

            except (json.JSONDecodeError, TypeError):

                data = {
                    "success": False,
                    "output": result.stdout,
                    "errors": (
                        result.stderr.strip()
                        or "Resposta inválida do processo administrativo."
                    )
                }

            if not isinstance(data, dict):
                data = {
                    "success": False,
                    "errors": "Resposta administrativa inválida."
                }

            if result.returncode != 0:
                data["success"] = False

                if not data.get("errors"):
                    data["errors"] = (
                        result.stderr.strip()
                        or "A operação administrativa foi cancelada ou falhou."
                    )

            return data

        except subprocess.TimeoutExpired:

            return {
                "success": False,
                "errors": "A operação excedeu o tempo limite."
            }

        except OSError as error:

            return {
                "success": False,
                "errors": str(error)
            }

    # --------------------------------------------------
    # SCRIPT VALIDATION
    # --------------------------------------------------

    def get_script_url(self, relative_path, version, filename):

        self.parse_version(version)

        if not isinstance(relative_path, str):
            raise ValueError("Caminho de script inválido.")

        expected_path = (
            f"versions-TEDIOS/{version}/{filename}"
        )

        if relative_path != expected_path:
            raise ValueError(
                "O caminho do script não corresponde à versão."
            )

        return f"{RAW_URL}/{expected_path}"

    # --------------------------------------------------
    # EXECUTE VERSION SCRIPT
    # --------------------------------------------------

    def execute_version_script(
        self,
        relative_path,
        version,
        filename,
        checksum=None
    ):

        script_path = None

        try:

            TEMP_DIR.mkdir(
                parents=True,
                exist_ok=True
            )

            url = self.get_script_url(
                relative_path,
                version,
                filename
            )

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

            if checksum is not None:

                self.validate_checksum(checksum)

                if downloaded_hash.lower() != checksum.lower():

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
            subprocess.TimeoutExpired,
            UnicodeDecodeError
        ) as error:

            return {
                "success": False,
                "output": "",
                "errors": str(error)
            }

        finally:

            if script_path and script_path.exists():

                try:
                    script_path.unlink()
                except OSError:
                    pass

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

        try:
            self.parse_version(version)

        except ValueError as error:

            return {
                "success": False,
                "errors": str(error)
            }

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

        installed_versions = history["versions"]

        if not installed_versions:

            return {
                "success": False,
                "errors": "Histórico de versões vazio."
            }

        if installed_versions[-1]["version"] != installed:

            return {
                "success": False,
                "errors": (
                    "O histórico não corresponde à versão instalada. "
                    "Verifique o registro antes de atualizar."
                )
            }

        versions = catalog["versions"]

        try:

            current_index = next(
                index
                for index, item in enumerate(versions)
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
                "errors": (
                    "A atualização deve seguir a ordem das versões."
                )
            }

        if target["type"] != "update":

            return {
                "success": False,
                "errors": (
                    "A versão selecionada não é uma atualização."
                )
            }

        checksum = target.get(
            "update_sha256",
            target.get("sha256")
        )

        result = self.execute_version_script(
            target["update"],
            version,
            "update.sh",
            checksum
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
                "output": result.get("output", ""),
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
                "output": result.get("output", ""),
                "errors": (
                    "A versão foi instalada, mas não foi possível "
                    "salvar o histórico. Verifique o sistema."
                )
            }

        return {
            "success": True,
            "output": (
                f"TediOS atualizado para {version}.\n"
                f"{result.get('output', '')}"
            )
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

        try:
            self.parse_version(version)

        except ValueError as error:

            return {
                "success": False,
                "errors": str(error)
            }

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
            version,
            "uninstall.sh",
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
                    "output": result.get("output", ""),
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
                    "output": result.get("output", ""),
                    "errors": str(error)
                }

        history["versions"] = remaining

        if not self.write_json(HISTORY_FILE, history):

            return {
                "success": False,
                "output": result.get("output", ""),
                "errors": (
                    "A desinstalação ocorreu, mas não foi possível "
                    "atualizar o histórico."
                )
            }

        return {
            "success": True,
            "output": (
                f"Versão {version} desinstalada.\n"
                f"{result.get('output', '')}"
            )
        }

    # --------------------------------------------------
    # INTERNAL ACTION
    # --------------------------------------------------

    def _execute_action(self, action, version):

        if os.geteuid() != 0:

            return {
                "success": False,
                "errors": (
                    "Esta operação exige permissões administrativas."
                )
            }

        try:
            self.parse_version(version)

        except ValueError as error:

            return {
                "success": False,
                "errors": str(error)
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
            }, ensure_ascii=False))

            sys.exit(1)

        # Solicita autorização administrativa quando necessário.
        # Quando executado pelo pkexec, o processo já será root.

        result = manager.run_as_root(
            sys.argv[1],
            sys.argv[2]
        )

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        sys.exit(0 if result.get("success") else 1)

    print("TediOS Update - Version Manager")
    print("--------------------------------")

    print(json.dumps(
        manager.get_update_summary(),
        indent=4,
        ensure_ascii=False
    ))
```
