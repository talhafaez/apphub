"""APT package update checking and upgrade command builder."""

from dataclasses import dataclass
import re
import shutil
import subprocess

from core.logger import get_logger
from core.privilege_manager import PrivilegeManager, is_valid_package_name

logger = get_logger("update_manager")

_UPGRADABLE_RE = re.compile(
    r"^([^\s/]+)/\S+\s+(\S+)\s+\S+\s+\[upgradable from:\s*([^\]]+)\]"
)


@dataclass
class UpgradablePackage:
    """Represents an upgradable APT package."""

    name: str
    available_version: str
    installed_version: str


class UpdateManager:
    """Checks for upgradable packages using APT."""

    def __init__(self) -> None:
        self.privilege = PrivilegeManager()

    def is_available(self) -> bool:
        return shutil.which("apt") is not None

    def get_upgradable_packages(self) -> list[UpgradablePackage]:
        """Return currently known upgradable packages from APT."""
        if not self.is_available():
            return []
        try:
            proc = subprocess.run(
                ["apt", "list", "--upgradable"],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode != 0:
                logger.warning("apt list --upgradable failed: %s", proc.stderr.strip())
                return []

            results: list[UpgradablePackage] = []
            for line in proc.stdout.splitlines():
                match = _UPGRADABLE_RE.match(line.strip())
                if not match:
                    continue
                name, avail, installed = match.groups()
                if is_valid_package_name(name):
                    results.append(
                        UpgradablePackage(
                            name=name,
                            available_version=avail,
                            installed_version=installed,
                        )
                    )
            results.sort(key=lambda p: p.name.lower())
            return results
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error("Failed to check upgradable packages: %s", exc)
            return []

    def build_refresh_command(self) -> list[str]:
        return self.privilege.build_apt_command("update")

    def build_upgrade_command(self, packages: list[str] | None = None) -> list[str]:
        if packages:
            for pkg in packages:
                if not is_valid_package_name(pkg):
                    raise ValueError(f"Invalid package name: {pkg}")
            return self.privilege.build_apt_command("upgrade", packages)
        return self.privilege.build_apt_command("upgrade")
