"""DPKG database query helpers for installed packages and file ownership."""

from dataclasses import dataclass
import shutil
import subprocess

from core.logger import get_logger
from core.privilege_manager import is_valid_package_name

logger = get_logger("dpkg_manager")


@dataclass
class InstalledPackage:
    """Represents an installed Debian package from DPKG."""

    name: str
    version: str
    installed_size_kb: int
    summary: str
    status: str = "installed"


class DpkgManager:
    """Queries the local DPKG database safely."""

    def is_available(self) -> bool:
        return bool(shutil.which("dpkg") and shutil.which("dpkg-query"))

    def list_installed_packages(self) -> list[InstalledPackage]:
        """Return all currently installed Debian packages."""
        if not self.is_available():
            return []
        try:
            proc = subprocess.run(
                [
                    "dpkg-query",
                    "-W",
                    "-f=${Package}\t${Version}\t${Installed-Size}\t${db:Status-Abbrev}\t${binary:Summary}\n",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode != 0:
                logger.warning("dpkg-query failed: %s", proc.stderr.strip())
                return []

            packages: list[InstalledPackage] = []
            for line in proc.stdout.splitlines():
                parts = line.split("\t", 4)
                if len(parts) < 4:
                    continue
                name, version, size_str, status_abbrev = parts[:4]
                summary = parts[4] if len(parts) > 4 else ""
                if not status_abbrev.startswith("ii"):
                    continue
                try:
                    size_kb = int(size_str) if size_str.isdigit() else 0
                except ValueError:
                    size_kb = 0
                packages.append(
                    InstalledPackage(
                        name=name.strip(),
                        version=version.strip(),
                        installed_size_kb=size_kb,
                        summary=summary.strip(),
                    )
                )
            packages.sort(key=lambda p: p.name.lower())
            return packages
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error("Error querying installed packages: %s", exc)
            return []

    def is_package_installed(self, package_name: str) -> bool:
        """Check whether a specific package is installed."""
        if not is_valid_package_name(package_name) or not self.is_available():
            return False
        try:
            proc = subprocess.run(
                ["dpkg-query", "-W", "-f=${db:Status-Abbrev}", package_name],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return proc.returncode == 0 and proc.stdout.strip().startswith("ii")
        except (OSError, subprocess.TimeoutExpired):
            return False

    def find_owner_of_file(self, file_path: str) -> str:
        """Return the Debian package owning file_path, or empty string if unknown."""
        if not file_path or not self.is_available():
            return ""
        try:
            proc = subprocess.run(
                ["dpkg", "-S", file_path],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode != 0:
                return ""
            first_line = proc.stdout.splitlines()[0] if proc.stdout else ""
            if ":" in first_line:
                pkg = first_line.split(":", 1)[0].strip()
                # Handle diversions or multiple owners separated by comma
                if "," in pkg:
                    pkg = pkg.split(",", 1)[0].strip()
                return pkg
            return ""
        except (OSError, subprocess.TimeoutExpired):
            return ""

    def find_owners_bulk(self, file_paths: list[str]) -> dict[str, str]:
        """Map multiple file paths to their owning Debian packages."""
        mapping: dict[str, str] = {}
        if not file_paths or not self.is_available():
            return mapping

        # Query dpkg -S in batches to avoid excessive subprocess overhead
        batch_size = 50
        for i in range(0, len(file_paths), batch_size):
            batch = [p for p in file_paths[i : i + batch_size] if p.startswith("/")]
            if not batch:
                continue
            try:
                proc = subprocess.run(
                    ["dpkg", "-S", *batch],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    check=False,
                )
                for line in proc.stdout.splitlines():
                    if ": " not in line:
                        continue
                    pkg_part, path_part = line.split(": ", 1)
                    pkg = pkg_part.split(",", 1)[0].strip()
                    mapping[path_part.strip()] = pkg
            except (OSError, subprocess.TimeoutExpired) as exc:
                logger.debug("Bulk dpkg -S batch failed: %s", exc)
        return mapping

    def list_package_files(self, package_name: str) -> list[str]:
        """Return files installed by a Debian package."""
        if not is_valid_package_name(package_name) or not self.is_available():
            return []
        try:
            proc = subprocess.run(
                ["dpkg", "-L", package_name],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if proc.returncode != 0:
                return []
            return [line.strip() for line in proc.stdout.splitlines() if line.strip()]
        except (OSError, subprocess.TimeoutExpired):
            return []
