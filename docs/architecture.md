# AppHub Technical Architecture

## Layer Separation

1. **Core Layer (`core/`)**: Pure Python system integration with zero PyQt6 dependency, enabling headless unit testing and clean separation of concerns.
   - `desktop_entry.py`: FreeDesktop `.desktop` parser supporting localized keys, `OnlyShowIn`/`NotShowIn`, `NoDisplay`, `Hidden`, and category mapping.
   - `app_discovery.py`: XDG directory scanner with desktop-ID override priority and 5-tier search ranking.
   - `app_launcher.py`: Safe launcher using `Gio.DesktopAppInfo` or `shlex.split` + `subprocess.Popen(..., start_new_session=True, shell=False)`.
   - `privilege_manager.py`: Validates Debian package names and constructs `pkexec` + `apt-get` argument lists.
   - `apt_manager.py` & `dpkg_manager.py`: Read-only APT/DPKG queries (`apt-cache`, `dpkg-query`, `dpkg -S`, `dpkg -L`).
   - `cleanup_manager.py`: Scans `~/.config`, `~/.cache`, `~/.local/share`, `/etc`, and `/usr/local/share` for verified app-specific leftovers.
   - `process_manager.py`: Lists processes via `psutil`, matches them to discovered apps, and sends `SIGTERM`/`SIGKILL` while protecting critical system PIDs.

2. **UI Layer (`ui/`)**: Modular PyQt6 widgets and pages.
   - `MainWindow` (`ui/main_window.py`) coordinates navigation, shortcuts, themes, and status bar updates.
   - `FunctionWorker` (`ui/workers.py`) runs blocking queries on `QThreadPool`.
   - `PackageOperationDialog` (`ui/progress_dialog.py`) runs `pkexec apt-get` via `QProcess`, parsing APT `Progress: [XX%]` lines in real time.
