"""Tests for application discovery and ranked search."""

from pathlib import Path
import tempfile
import unittest

from core.app_discovery import AppDiscovery


class TestAppDiscovery(unittest.TestCase):
    def test_discover_valid_hidden_invalid_and_duplicate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            high_dir = Path(tmp) / "user_apps"
            low_dir = Path(tmp) / "sys_apps"
            high_dir.mkdir()
            low_dir.mkdir()

            # Duplicate ID: user_apps/editor.desktop overrides sys_apps/editor.desktop
            (low_dir / "editor.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=System Editor\nExec=gedit\n",
                encoding="utf-8",
            )
            (high_dir / "editor.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Custom Editor\nExec=gedit --new-window\nIcon=\nCategories=Development;\n",
                encoding="utf-8",
            )
            # Hidden entry
            (low_dir / "secret.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Secret\nExec=true\nHidden=true\n",
                encoding="utf-8",
            )
            # Invalid entry
            (low_dir / "corrupt.desktop").write_text("not a valid desktop file", encoding="utf-8")

            discovery = AppDiscovery(search_dirs=[high_dir, low_dir])
            visible = discovery.discover(include_hidden=False)
            self.assertEqual(len(visible), 1)
            self.assertEqual(visible[0].name, "Custom Editor")
            self.assertEqual(visible[0].icon, "")

            all_apps = discovery.discover(include_hidden=True)
            self.assertEqual(len(all_apps), 2)

    def test_search_ranking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "a.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Terminal\nExec=xterm\n", encoding="utf-8"
            )
            (d / "b.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Terminal Emulator\nExec=gnome-terminal\n",
                encoding="utf-8",
            )
            (d / "c.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=My App\nComment=Launch terminal\nExec=true\n",
                encoding="utf-8",
            )
            apps = AppDiscovery(search_dirs=[d]).discover()
            ranked = AppDiscovery.rank_search(apps, "terminal")
            self.assertEqual([a.name for a in ranked], ["Terminal", "Terminal Emulator", "My App"])
