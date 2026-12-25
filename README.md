# AppHub — Linux Application Manager

**Subtitle:** *Your Linux Applications, All in One Place.*

AppHub is a modern PyQt6 desktop application launcher and package manager built for Debian-based Linux distributions as an Operating System Lab project. It demonstrates real Linux operating system concepts including FreeDesktop `.desktop` discovery, safe process creation and execution, APT/DPKG package management, PolicyKit (`pkexec`) privilege escalation, process monitoring (`SIGTERM`/`SIGKILL`), and verified leftover file cleanup.

## 1. Project Objectives

1. **Launch** installed Linux applications through a graphical interface.
2. **Install** new applications through the GUI using APT and PolicyKit.
3. **Uninstall** existing applications cleanly via APT/DPKG.
4. **Completely remove** applications (Purge) and scan for verified leftover files with strict safety controls.
5. **Manage** all installed applications, favorites, recent history, running processes, and updates in one centralized interface.

## 2. Features

- **Dashboard**: Live statistics (installed apps, recent launches, running processes, available updates), quick actions, pinned favorites, recently used apps, and popular categories.
- **Core Launcher (All Applications & Categories)**: Discovers `.desktop` files across XDG directories, respects `NoDisplay`, `Hidden`, `OnlyShowIn`, and `NotShowIn`, supports Grid & List views, and provides ranked real-time search.
- **Safe Application Launching**: Uses `Gio.DesktopAppInfo` or `shlex`-parsed `subprocess.Popen(..., start_new_session=True, shell=False)` with field-code stripping and terminal emulator wrapping.
- **APT Package Installer**: Searches APT repositories asynchronously, distinguishes GUI vs CLI/library packages, and runs `pkexec apt-get install` via `QProcess` with live log streaming.
- **Uninstaller & Complete Removal (Purge)**: Lists DPKG packages, supports standard removal (`apt-get remove`) and complete removal (`apt-get purge`), plus an optional **Leftover File Scanner** with strict path safety rules.
- **Favorites & Recently Used**: Drag-and-drop favorite reordering, launch count & timestamp tracking, and history clearing.
- **Running Applications**: Inspects active processes via `psutil`, matches them to discovered apps, distinguishes AppHub-started vs external processes, and supports `SIGTERM` and confirmed `SIGKILL`.
- **Application Updates**: Checks `apt list --upgradable`, refreshes APT cache, and upgrades selected or all packages.
- **Themes & Settings**: Persistent Dark, Light, and System themes, icon sizing, export/import favorites, and genuine System Information panel.

## 3. Technologies Used

- **Language**: Python 3
- **GUI Framework**: PyQt6
- **System Integration**: `Gio.DesktopAppInfo`, `subprocess`, `psutil`, `QProcess`, `QThreadPool`
- **Package Management**: APT (`apt`, `apt-cache`, `apt-get`) & DPKG (`dpkg`, `dpkg-query`)
- **Privilege Escalation**: PolicyKit (`pkexec`)
- **Packaging**: `dpkg-deb` (`.deb` package)
- **Testing**: `pytest` / `unittest`

## 4. Architecture Overview

AppHub separates system logic (`core/`) from the PyQt6 presentation layer (`ui/`). Long-running queries run in `QThreadPool` workers (`ui/workers.py`), and privileged APT operations run asynchronously in `QProcess` (`ui/progress_dialog.py`) so the GUI never freezes. See [docs/architecture.md](docs/architecture.md) for details.

## 5. Project Directory Structure

```text
application/
├── main.py
├── requirements.txt
├── LICENSE
├── README.md
├── assets/
│   ├── icons/apphub.svg
│   └── styles/{dark.qss, light.qss}
├── core/
│   ├── app_discovery.py
│   ├── app_launcher.py
│   ├── apt_manager.py
│   ├── cleanup_manager.py
│   ├── desktop_entry.py
│   ├── dpkg_manager.py
│   ├── logger.py
│   ├── package_manager.py
│   ├── privilege_manager.py
│   ├── process_manager.py
│   ├── settings_manager.py
│   ├── system_info.py
│   └── update_manager.py
├── data/default_settings.json
├── ui/
│   ├── main_window.py
│   ├── sidebar.py
│   ├── topbar.py
│   ├── dashboard.py
│   ├── applications_page.py
│   ├── install_page.py
│   ├── uninstall_page.py
│   ├── favorites_page.py
│   ├── recent_page.py
│   ├── running_page.py
│   ├── updates_page.py
│   ├── settings_page.py
│   ├── about_page.py
│   ├── details_dialog.py
│   ├── progress_dialog.py
│   ├── icon_helper.py
│   ├── workers.py
│   └── widgets/{app_card.py, confirmation_dialog.py, search_bar.py, stat_card.py}
├── tests/
├── packaging/
└── docs/
```

## 6. Dependencies

On Debian, Ubuntu, Linux Mint, or Kali Linux:

```bash
sudo apt update
sudo apt install -y python3 python3-pyqt6 python3-psutil python3-gi python3-pytest policykit-1
```

## 7. Running from Source

```bash
python3 main.py
```

> **Note:** Never run AppHub as `root`. AppHub enforces this at startup and uses `pkexec` only for explicit package operations.

## 8. Building and Installing the Debian Package

Build the `.deb` package:

```bash
./packaging/build_deb.sh
```

Install the generated package:

```bash
sudo apt install ./dist/apphub_1.0.0_all.deb
```

Launch from your desktop application menu (**AppHub**) or run `apphub` in a terminal.

Uninstall the package:

```bash
sudo apt remove apphub
```

## 9. Security Considerations

- **No root GUI**: `main.py` refuses to start if `os.geteuid() == 0`.
- **No `shell=True`**: All subprocess and `pkexec` calls use validated argument lists.
- **Strict package name validation**: Debian package names are validated against `^[a-z0-9][a-z0-9+.-]{0,127}(:[a-z0-9-]+)?$`.
- **Safe leftover cleanup**: Rejects path traversal, symlinks, shared libraries (`.so`), home directories, and base system directories; requires explicit confirmation.

## 10. Testing

Run the automated test suite with `pytest` or `unittest`:

```bash
pytest -v
# or
python3 -m unittest discover -s tests -v
```

## 11. Known Limitations

- Package installation, removal, and updates target **Debian-based distributions** using APT/DPKG.
- Snap and Flatpak packages are not managed by the APT/DPKG backend (though their `.desktop` entries are still discovered and launchable).
- System-level leftover files in `/etc` or `/usr/local/share` are flagged as *Review Required* and are not deleted without root permissions.

## 12. Future Improvements

- Optional Flatpak / Snap backend plugins.
- AppStream metadata integration for richer screenshots and ratings before installing.
- Polkit `.policy` XML file for finer-grained action descriptions.
