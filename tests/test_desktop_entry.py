"""Tests for FreeDesktop .desktop entry parsing."""

from pathlib import Path
import tempfile
import unittest

from core.desktop_entry import parse_desktop_file


class TestDesktopEntry(unittest.TestCase):
    def test_parse_valid_desktop_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "firefox.desktop"
            p.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Firefox Web Browser\n"
                "GenericName=Web Browser\n"
                "Comment=Browse the World Wide Web\n"
                "Exec=firefox %u\n"
                "Icon=firefox\n"
                "Categories=Network;WebBrowser;\n"
                "Terminal=false\n",
                encoding="utf-8",
            )
            app = parse_desktop_file(p)
            self.assertIsNotNone(app)
            assert app is not None
            self.assertEqual(app.name, "Firefox Web Browser")
            self.assertEqual(app.primary_category, "Internet")
            self.assertTrue(app.is_visible)
            self.assertFalse(app.terminal)

    def test_ignore_non_application_or_missing_exec(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "link.desktop"
            p1.write_text("[Desktop Entry]\nType=Link\nName=Docs\nURL=https://example.com\n", encoding="utf-8")
            self.assertIsNone(parse_desktop_file(p1))

            p2 = Path(tmp) / "broken.desktop"
            p2.write_text("[Desktop Entry]\nType=Application\nName=Broken\n", encoding="utf-8")
            self.assertIsNone(parse_desktop_file(p2))

    def test_hidden_and_nodisplay_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "helper.desktop"
            p.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Helper\n"
                "Exec=/usr/bin/true\n"
                "NoDisplay=true\n",
                encoding="utf-8",
            )
            app = parse_desktop_file(p)
            self.assertIsNotNone(app)
            assert app is not None
            self.assertFalse(app.is_visible)

    def test_only_show_in_respects_desktop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "kde-only.desktop"
            p.write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=KDE Tool\n"
                "Exec=/usr/bin/true\n"
                "OnlyShowIn=KDE;\n",
                encoding="utf-8",
            )
            app_gnome = parse_desktop_file(p, current_desktop="GNOME")
            app_kde = parse_desktop_file(p, current_desktop="KDE")
            assert app_gnome is not None and app_kde is not None
            self.assertFalse(app_gnome.is_visible)
            self.assertTrue(app_kde.is_visible)
