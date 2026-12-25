"""System and Linux distribution information helpers."""

from dataclasses import dataclass
import os
from pathlib import Path
import platform
import shutil
import sys


@dataclass
class SystemInfo:
    """Genuine host Linux and runtime environment details."""

    distro_name: str
    distro_version: str
    distro_id: str
    distro_id_like: str
    kernel_version: str
    architecture: str
    desktop_environment: str
    python_version: str
    pyqt_version: str
    apt_available: bool
    dpkg_available: bool
    pkexec_available: bool
    is_debian_based: bool
    compatibility_note: str


def _parse_os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            data[key.strip()] = val.strip().strip('"').strip("'")
    except OSError:
        pass
    return data


def _get_pyqt_version() -> str:
    try:
        from PyQt6.QtCore import PYQT_VERSION_STR

        return PYQT_VERSION_STR
    except ImportError:
        return "Not installed"


def collect_system_info() -> SystemInfo:
    """Collect real Linux distribution, desktop, and tool availability."""
    os_rel = _parse_os_release()
    distro_name = os_rel.get("NAME") or os_rel.get("PRETTY_NAME") or platform.system()
    distro_version = os_rel.get("VERSION_ID") or os_rel.get("VERSION") or platform.release()
    distro_id = os_rel.get("ID", "").lower()
    distro_id_like = os_rel.get("ID_LIKE", "").lower()

    apt_available = bool(shutil.which("apt") and shutil.which("apt-cache"))
    dpkg_available = bool(shutil.which("dpkg") and shutil.which("dpkg-query"))
    pkexec_available = bool(shutil.which("pkexec"))

    debian_ids = {"debian", "ubuntu", "linuxmint", "pop", "kali", "raspbian", "zorin", "elementary"}
    tokens = set(distro_id_like.split()) | {distro_id}
    is_debian_based = bool(tokens & debian_ids) and apt_available and dpkg_available

    if is_debian_based:
        note = "Supported Debian-based distribution with APT and DPKG."
    elif apt_available and dpkg_available:
        note = "APT/DPKG detected, though distribution is not explicitly Debian-listed."
    else:
        note = (
            "Unsupported distribution for package management: APT/DPKG tools are unavailable. "
            "Application discovery and launching remain available."
        )

    desktop = (
        os.environ.get("XDG_CURRENT_DESKTOP")
        or os.environ.get("DESKTOP_SESSION")
        or "Unknown"
    )

    return SystemInfo(
        distro_name=distro_name,
        distro_version=distro_version,
        distro_id=distro_id,
        distro_id_like=distro_id_like,
        kernel_version=platform.release(),
        architecture=platform.machine(),
        desktop_environment=desktop,
        python_version=sys.version.split()[0],
        pyqt_version=_get_pyqt_version(),
        apt_available=apt_available,
        dpkg_available=dpkg_available,
        pkexec_available=pkexec_available,
        is_debian_based=is_debian_based,
        compatibility_note=note,
    )
