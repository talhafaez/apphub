"""Unified package management facade combining APT, DPKG, and PolicyKit."""

import os
import shutil

from core.apt_manager import AptManager, AptPackageInfo
from core.desktop_entry import DesktopApp
from core.dpkg_manager import DpkgManager, InstalledPackage
from core.privilege_manager import PrivilegeManager, is_valid_package_name


class PackageManager:
    """High-level package management coordinator."""

    def __init__(self) -> None:
        self.apt = AptManager()
        self.dpkg = DpkgManager()
        self.privilege = PrivilegeManager()

    def is_ready(self) -> bool:
        return self.apt.is_available() and self.dpkg.is_available()

    def search_packages(self, query: str, limit: int = 80) -> list[AptPackageInfo]:
        results = self.apt.search(query, limit=limit)
        if not results:
            return results
        installed_names = {pkg.name for pkg in self.dpkg.list_installed_packages()}
        for item in results:
            item.is_installed = item.name in installed_names
        return results

    def get_package_info(self, package_name: str) -> AptPackageInfo | None:
        info = self.apt.get_package_details(package_name)
        if info is not None:
            info.is_installed = self.dpkg.is_package_installed(package_name)
        return info

    def list_installed(self) -> list[InstalledPackage]:
        return self.dpkg.list_installed_packages()

    def enrich_desktop_apps(self, apps: list[DesktopApp]) -> None:
        """Populate package_name, version, and install_source on discovered DesktopApps."""
        probe_paths: list[str] = []
        app_probes: dict[str, list[str]] = {}

        for app in apps:
            candidates: list[str] = []
            if app.desktop_file.startswith("/usr/"):
                candidates.append(app.desktop_file)
                real_df = os.path.realpath(app.desktop_file)
                if real_df.startswith("/usr/") and real_df not in candidates:
                    candidates.append(real_df)

            exe = app.executable_name
            if exe:
                resolved_exe = exe if os.path.isabs(exe) else (shutil.which(exe) or "")
                if resolved_exe:
                    for p in (resolved_exe, os.path.realpath(resolved_exe)):
                        if p.startswith("/") and p not in candidates:
                            candidates.append(p)

            app_probes[app.desktop_id] = candidates
            for p in candidates:
                if p not in probe_paths:
                    probe_paths.append(p)

        owners = self.dpkg.find_owners_bulk(probe_paths)
        installed_map = {pkg.name: pkg for pkg in self.dpkg.list_installed_packages()}

        for app in apps:
            pkg_name = ""
            for p in app_probes.get(app.desktop_id, []):
                if p in owners:
                    pkg_name = owners[p]
                    break

            if pkg_name:
                app.package_name = pkg_name
                app.install_source = "APT / DPKG"
                if pkg_name in installed_map:
                    app.version = installed_map[pkg_name].version
            elif "/.local/share/applications" in app.desktop_file:
                app.install_source = "User Local (.desktop)"
            elif app.desktop_file.startswith("/usr/local/"):
                app.install_source = "Manual / Local System"
            else:
                app.install_source = "System (Unidentified Package)"

    def find_related_packages(self, app: DesktopApp) -> list[InstalledPackage]:
        """Find the primary owning package and closely related installed DPKG packages."""
        installed = self.dpkg.list_installed_packages()
        if not installed:
            return []

        installed_map = {pkg.name: pkg for pkg in installed}
        related: list[InstalledPackage] = []
        seen: set[str] = set()

        if app.package_name and app.package_name in installed_map:
            related.append(installed_map[app.package_name])
            seen.add(app.package_name)

        tokens: set[str] = set()
        for raw in (app.package_name, app.executable_name):
            tok = (raw or "").strip().lower()
            if len(tok) >= 3:
                tokens.add(tok)

        for pkg in installed:
            if pkg.name in seen:
                continue
            pname = pkg.name.lower()
            if any(pname == t or pname.startswith(f"{t}-") or pname.startswith(f"{t}:") for t in tokens):
                related.append(pkg)
                seen.add(pkg.name)
                if len(related) >= 15:
                    break

        return related

    def build_install_command(self, package_name: str) -> list[str]:
        if not is_valid_package_name(package_name):
            raise ValueError(f"Invalid package name: {package_name}")
        return self.privilege.build_apt_command("install", [package_name])

    def build_remove_command(self, packages: str | list[str], purge: bool = False) -> list[str]:
        pkg_list = [packages] if isinstance(packages, str) else list(packages)
        if not pkg_list:
            raise ValueError("At least one package name is required.")
        for pkg in pkg_list:
            if not is_valid_package_name(pkg):
                raise ValueError(f"Invalid package name: {pkg}")
        action = "purge" if purge else "remove"
        return self.privilege.build_apt_command(action, pkg_list)

    def build_update_cache_command(self) -> list[str]:
        return self.privilege.build_apt_command("update")
