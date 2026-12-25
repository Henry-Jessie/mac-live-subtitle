import unittest
from unittest.mock import MagicMock, patch

from AppKit import NSApplication

from tests.test_settings_store import FakeCredentials, FakeDefaults
from ui_macos.application import ApplicationDelegate, _build_main_menu, main
from ui_macos.settings_store import SettingsStore


class ApplicationDelegateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = NSApplication.sharedApplication()

    def setUp(self):
        store = SettingsStore(
            defaults=FakeDefaults(),
            credentials=FakeCredentials(),
        )
        self.delegate = ApplicationDelegate.alloc().init().configure(
            settings_store=store,
            create_status_item=False,
            panel_autosave_name=None,
        )
        self.delegate.start()

    def tearDown(self):
        self.delegate.status_popover.close()
        self.delegate.subtitle_panel.close()
        self.delegate.settings_window.window.close()

    def test_launch_builds_ui_and_shows_subtitle_panel(self):
        self.assertIsNotNone(self.delegate.controller)
        self.assertIsNotNone(self.delegate.subtitle_panel)
        self.assertIsNotNone(self.delegate.settings_window)
        self.assertIsNotNone(self.delegate.status_popover)
        self.assertTrue(self.delegate.subtitle_panel.is_visible())

    def test_saved_display_preferences_update_panel(self):
        preferences = self.delegate.settings_store.load()
        from dataclasses import replace

        updated = replace(
            preferences,
            original_font_size=16,
            translated_font_size=22,
            background_opacity=0.61,
        )
        self.delegate.settings_saved(updated, True)

        self.assertEqual(
            self.delegate.subtitle_panel.original_font_size,
            16,
        )
        self.assertEqual(
            self.delegate.subtitle_panel.translated_font_size,
            22,
        )
        self.assertEqual(
            self.delegate.subtitle_panel.background_opacity,
            0.61,
        )

    def test_subtitle_toolbar_pin_persists_and_syncs_settings(self):
        self.delegate.subtitle_panel.toolbar_target.togglePin_(None)

        preferences = self.delegate.settings_store.load()
        self.assertFalse(preferences.always_on_top)
        self.assertEqual(
            self.delegate.settings_window.always_on_top.state(),
            0,
        )

    def test_main_menu_routes_standard_edit_shortcuts(self):
        menu = _build_main_menu()
        edit_menu = menu.itemAtIndex_(0).submenu()
        shortcuts = {
            item.action(): item.keyEquivalent()
            for item in edit_menu.itemArray()
        }

        self.assertEqual(
            shortcuts,
            {
                "cut:": "x",
                "copy:": "c",
                "paste:": "v",
                "selectAll:": "a",
            },
        )
        self.assertTrue(
            all(item.target() is None for item in edit_menu.itemArray())
        )

    def test_lock_and_unlock_flow_restores_panel_and_menu_state(self):
        self.delegate.subtitle_panel.toolbar_target.toggleClickThrough_(None)
        self.assertTrue(self.delegate.subtitle_panel.click_through)
        self.assertTrue(self.delegate.subtitle_panel.toolbar.isHidden())
        self.assertEqual(
            self.delegate.status_popover.subtitle_item.title(),
            "Unlock Subtitle Window",
        )

        # Clicking the unified menu item unlocks and restores the panel
        self.delegate.status_popover.showSubtitles_(None)
        self.assertFalse(self.delegate.subtitle_panel.click_through)
        self.assertFalse(self.delegate.subtitle_panel.toolbar.isHidden())
        self.assertEqual(
            self.delegate.status_popover.subtitle_item.title(),
            "Subtitle Window",
        )

        # Reopening the app also unlocks a locked panel
        self.delegate.subtitle_panel.set_click_through(True)
        self.delegate.applicationShouldHandleReopen_hasVisibleWindows_(
            self.app,
            True,
        )
        self.assertFalse(self.delegate.subtitle_panel.click_through)

    def test_settings_saved_syncs_translation_enabled_to_panel(self):
        from dataclasses import replace
        from core.application_controller import ApplicationState

        preferences = self.delegate.settings_store.load()
        self.delegate.settings_saved(
            replace(preferences, translation_enabled=False),
            True,
        )
        self.assertFalse(self.delegate.subtitle_panel.translation_enabled)
        self.assertFalse(self.delegate.subtitle_panel.mode_button.isEnabled())

        # While a pipeline is running, saving translation_enabled does not
        # desynchronize the active panel before the next start.
        self.delegate.controller.lifecycle.state = ApplicationState.RUNNING
        self.delegate.settings_saved(
            replace(preferences, translation_enabled=True),
            True,
        )
        self.assertFalse(self.delegate.subtitle_panel.translation_enabled)

    def test_main_registers_initial_tooltip_delay_before_creating_app(self):
        events = []

        class _FakeDefaults:
            def registerDefaults_(self, mapping):
                events.append(("registerDefaults", dict(mapping)))

        class _FakeDefaultsClass:
            @staticmethod
            def standardUserDefaults():
                return _FakeDefaults()

        fake_app = MagicMock()

        class _FakeAppClass:
            @staticmethod
            def sharedApplication():
                events.append(("sharedApplication", None))
                return fake_app

        fake_delegate = MagicMock()
        fake_delegate.init.return_value = fake_delegate
        fake_delegate.configure.return_value = fake_delegate

        class _FakeDelegateClass:
            @staticmethod
            def alloc():
                return fake_delegate

        with (
            patch("ui_macos.application.NSUserDefaults", _FakeDefaultsClass),
            patch("ui_macos.application.NSApplication", _FakeAppClass),
            patch("ui_macos.application._build_main_menu", return_value="menu"),
            patch(
                "ui_macos.application.ApplicationDelegate",
                _FakeDelegateClass,
            ),
            patch("ui_macos.application.signal.signal"),
            patch("ui_macos.application.AppHelper.runEventLoop"),
        ):
            main()

        self.assertEqual(
            events[:2],
            [
                ("registerDefaults", {"NSInitialToolTipDelay": 350}),
                ("sharedApplication", None),
            ],
        )


if __name__ == "__main__":
    unittest.main()
