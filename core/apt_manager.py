"""APT package search and metadata query helpers."""

from dataclasses import dataclass
import shutil
import subprocess

from core.logger import get_logger
from core.privilege_manager import is_valid_package_name

logger = get_logger("apt_manager")


@dataclass
class AptPackageInfo:
    """Represents a package result from APT cache."""

    name: str
    summary: str
    version: str = ""
    installed_size: str = ""
    description: str = ""
    section: str = ""
    is_installed: bool = False
    has_gui_hint: bool = False


class AptManager:
    """Queries APT cache safely without modifying the system directly."""

    def is_available(self) -> bool:
        return bool(shutil.which("apt-cache") and shutil.which("apt"))

    def search(self, query: str, limit: int = 80) -> list[AptPackageInfo]:
        """Search APT packages matching query."""
        q = query.strip()
        if not q or not self.is_available():
            return []

        try:
            proc = subprocess.run(
                ["apt-cache", "search", q],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            if proc.returncode != 0:
                logger.warning("apt-cache search failed: %s", proc.stderr.strip())
                return []

            results: list[AptPackageInfo] = []
            for line in proc.stdout.splitlines():
                if " - " not in line:
                    continue
                name, summary = line.split(" - ", 1)
                name = name.strip()
                if not is_valid_package_name(name):
                    continue
                results.append(AptPackageInfo(name=name, summary=summary.strip()))
                if len(results) >= limit:
                    break
            return results
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error("APT search error: %s", exc)
            return []

    def get_package_details(self, package_name: str) -> AptPackageInfo | None:
        """Fetch detailed metadata for a single package via apt-cache show."""
        if not is_valid_package_name(package_name) or not self.is_available():
            return None
        try:
            proc = subprocess.run(
                ["apt-cache", "show", package_name],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                return None

            fields: dict[str, str] = {}
            desc_lines: list[str] = []
            in_desc = False
            for line in proc.stdout.splitlines():
                if not line.strip():
                    # Only parse the first (candidate) stanza
                    if fields:
                        break
                    continue
                if line.startswith(" ") and in_desc:
                    desc_lines.append(line.strip())
                    continue
                in_desc = False
                if ":" in line:
                    key, val = line.split(":", 1)
                    k = key.strip()
                    v = val.strip()
                    fields[k] = v
                    if k == "Description" or k == "Description-en":
                        in_desc = True
                        desc_lines = [v]

            summary = desc_lines[0] if desc_lines else ""
            full_desc = "\n".join(desc_lines)
            section = fields.get("Section", "")
            gui_sections = {"x11", "gnome", "kde", "graphics", "video", "sound", "editors", "web", "games", "utils"}
            has_gui = any(tok in section.lower() for tok in gui_sections)

            return AptPackageInfo(
                name=fields.get("Package", package_name),
                summary=summary,
                version=fields.get("Version", ""),
                installed_size=fields.get("Installed-Size", ""),
                description=full_desc,
                section=section,
                has_gui_hint=has_gui,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.error("apt-cache show error for %s: %s", package_name, exc)
            return None
