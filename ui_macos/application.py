import signal
from dataclasses import replace

import objc
from AppKit import (
    NSApp,
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSMenu,
    NSMenuItem,
)
from Foundation import NSLog, NSObject, NSUserDefaults
from PyObjCTools import AppHelper

from core.application_controller import ApplicationState
from ui_macos.controller import NativeApplicationController
from ui_macos.settings_store import SettingsStore
from ui_macos.settings_window import SettingsWindow
from ui_macos.status_popover import StatusPopover
from ui_macos.subtitle_panel import SubtitlePanel


class ApplicationDelegate(NSObject):
    @objc.python_method
    def configure(
        self,
        *,
        settings_store=None,
        create_status_item: bool = True,
        panel_autosave_name: str | None = "MacLiveSubtitlePanel",
    ):
        self.settings_store = settings_store
        self.create_status_item = create_status_item
        self.panel_autosave_name = panel_autosave_name
        self.started = False
        return self

    def applicationDidFinishLaunching_(self, _notification) -> None:
        self.start()

    @objc.python_method
    def start(self) -> None:
        if self.started:
            return
        if self.settings_store is None:
            self.settings_store = SettingsStore()
        preferences = self.settings_store.load()
        language = self.settings_store.interface_language()
        self.subtitle_panel = SubtitlePanel(
            original_font_size=preferences.original_font_size,
            translated_font_size=preferences.translated_font_size,
            always_on_top=preferences.always_on_top,
            background_opacity=preferences.background_opacity,
            translation_enabled=preferences.translation_enabled,
            display_mode=preferences.display_mode,
            show_timestamps=preferences.show_timestamps,
            interface_language=language,
            autosave_name=self.panel_autosave_name,
        )
        self.controller = NativeApplicationController(
            self.settings_store,
            self.subtitle_panel,
            interface_language=language,
        )
        self.settings_window = SettingsWindow.alloc().init().configure(
            store=self.settings_store,
            saved_callback=self.settings_saved,
            language_changed_callback=self.interface_language_changed,
        )
        self.status_popover = StatusPopover.alloc().init().configure(
            controller=self.controller,
            subtitle_panel=self.subtitle_panel,
            open_settings=self.open_settings,
            quit_application=self.quit_application,
            unlock_panel=self.unlock_subtitle_panel,
            interface_language=language,
            create_status_item=self.create_status_item,
        )
        self.subtitle_panel.configure_controls(
            toggle_running=self.controller.toggle_running,
            stop=self.controller.stop,
            open_settings=self.open_settings,
            pin_changed=self.subtitle_pin_changed,
            display_mode_changed=self.subtitle_display_mode_changed,
            click_through_changed=self.subtitle_click_through_changed,
        )
        self.controller.state_changed = self.application_state_changed
        self.started = True
        self.subtitle_panel.show()
        NSLog("Mac Live Subtitle initialized")

    @objc.python_method
    def application_state_changed(self, state: ApplicationState) -> None:
        self.status_popover.refresh(state)
        self.subtitle_panel.refresh_controls(state)

    @objc.python_method
    def interface_language_changed(self, language: str) -> None:
        self.subtitle_panel.set_interface_language(language)
        self.status_popover.set_interface_language(language)
        self.controller.set_interface_language(language)

    @objc.python_method
    def open_settings(self) -> None:
        NSApp.activateIgnoringOtherApps_(True)
        self.settings_window.show()

    @objc.python_method
    def unlock_subtitle_panel(self) -> None:
        self.subtitle_panel.set_click_through(False)
        self.subtitle_panel.show()
        NSApp.activateIgnoringOtherApps_(True)

    @objc.python_method
    def subtitle_click_through_changed(self, locked: bool) -> None:
        self.status_popover.set_panel_locked(locked)

    @objc.python_method
    def subtitle_pin_changed(self, enabled: bool) -> None:
        preferences = replace(
            self.settings_store.load(),
            always_on_top=enabled,
        )
        self.settings_store.save(preferences)
        self.settings_window.set_always_on_top(enabled)

    @objc.python_method
    def subtitle_display_mode_changed(self, mode: str) -> None:
        preferences = replace(
            self.settings_store.load(),
            display_mode=mode,
        )
        self.settings_store.save(preferences)
        self.settings_window.set_display_mode(mode)

    @objc.python_method
    def settings_saved(self, preferences, persisted: bool) -> None:
        self.subtitle_panel.apply_display_preferences(
            original_font_size=preferences.original_font_size,
            translated_font_size=preferences.translated_font_size,
            always_on_top=preferences.always_on_top,
            background_opacity=preferences.background_opacity,
            display_mode=preferences.display_mode,
            show_timestamps=preferences.show_timestamps,
        )
        if persisted:
            if self.controller.state in {
                ApplicationState.IDLE,
                ApplicationState.FAILED,
            }:
                self.subtitle_panel.set_translation_enabled(
                    preferences.translation_enabled
                )
            self.status_popover.refresh(self.controller.state)

    @objc.python_method
    def quit_application(self) -> None:
        if self.controller.state in {
            ApplicationState.IDLE,
            ApplicationState.FAILED,
        }:
            NSApp.terminate_(None)
            return
        self.controller.stop(
            completion=lambda: NSApp.terminate_(None)
        )

    def applicationShouldHandleReopen_hasVisibleWindows_(
        self,
        _application,
        _has_visible_windows,
    ):
        if self.subtitle_panel.click_through:
            self.subtitle_panel.set_click_through(False)
        self.subtitle_panel.show()
        self.status_popover.refresh(self.controller.state)
        return True

    def applicationWillTerminate_(self, _notification) -> None:
        if not self.started:
            return
        self.status_popover.close()
        self.subtitle_panel.close()


_delegate = None


def _build_main_menu():
    main_menu = NSMenu.alloc().initWithTitle_("")
    edit_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
        "Edit",
        None,
        "",
    )
    edit_menu = NSMenu.alloc().initWithTitle_("Edit")
    edit_item.setSubmenu_(edit_menu)
    main_menu.addItem_(edit_item)

    for title, action, key in (
        ("Cut", "cut:", "x"),
        ("Copy", "copy:", "c"),
        ("Paste", "paste:", "v"),
        ("Select All", "selectAll:", "a"),
    ):
        edit_menu.addItem_(
            NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                title,
                action,
                key,
            )
        )
    return main_menu


def main() -> None:
    global _delegate
    NSUserDefaults.standardUserDefaults().registerDefaults_(
        {"NSInitialToolTipDelay": 350}
    )
    application = NSApplication.sharedApplication()
    application.setActivationPolicy_(
        NSApplicationActivationPolicyAccessory
    )
    application.setMainMenu_(_build_main_menu())
    _delegate = ApplicationDelegate.alloc().init().configure()
    application.setDelegate_(_delegate)
    signal.signal(
        signal.SIGINT,
        lambda *_: AppHelper.callAfter(_delegate.quit_application),
    )
    AppHelper.runEventLoop()
