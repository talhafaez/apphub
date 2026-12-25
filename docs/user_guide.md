# AppHub User Guide

## Keyboard Shortcuts

| Shortcut | Action |
| -------- | ------ |
| `Ctrl + K` / `Ctrl + F` | Focus global search |
| `Ctrl + R` | Refresh applications |
| `Ctrl + 1` | Go to Dashboard |
| `Ctrl + 2` | Go to All Applications |
| `Ctrl + 3` | Go to Favorites |
| `Ctrl + I` | Go to Install Applications |
| `Ctrl + ,` | Open Settings |
| `Esc` | Clear search |

## Launching & Managing Applications

- **Launch**: Click **Launch** on any card, double-click a card, or right-click → **Open**.
- **Favorites**: Click the star (`☆`/`★`) on a card, or reorder them via drag-and-drop on the **Favorites** page.
- **Details**: Click **Details** to inspect package ownership, desktop entry path, launch count, or scan for leftover files.

## Installing & Removing Packages

- **Install**: Go to **Install Apps**, search for a package, and click **Install**. Authorize with PolicyKit when prompted.
- **Uninstall vs Purge**:
  - **Uninstall** (`apt-get remove`) removes the application package while keeping system configuration files.
  - **Purge** (`apt-get purge`) removes the package and its system-level configuration files, and offers a **Leftover File Scan** for user configuration/cache directories.
