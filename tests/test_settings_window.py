import unittest
from unittest.mock import call, patch

from AppKit import NSApplication, NSTextFieldRoundedBezel

from tests.test_settings_store import FakeCredentials, FakeDefaults
from ui_macos.settings_store import SettingsStore
from ui_macos.settings_window import (
    CONTROL_FONT_SIZE,
    CONTROL_WIDTH,
    FORM_COLUMN_SPACING,
    FORM_LABEL_WIDTH,
    FUNASR_API_KEY_GUIDES,
    FUNASR_ENDPOINTS,
    PANE_CONTENT_WIDTH,
    SAVED_KEY_PLACEHOLDER,
    SettingsWindow,
)


class FakeTextNotification:
    def __init__(self, field):
        self.field = field

    def object(self):
        return self.field


class SettingsWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = NSApplication.sharedApplication()

    def setUp(self):
        self.defaults = FakeDefaults()
        self.credentials = FakeCredentials()
        self.store = SettingsStore(
            defaults=self.defaults,
            credentials=self.credentials,
        )
        self.saved = []
        self.settings = SettingsWindow.alloc().init().configure(
            store=self.store,
            saved_callback=lambda preferences, persisted: self.saved.append(
                (preferences, persisted)
            ),
        )
        self.settings._load()

    def tearDown(self):
        self.settings.window.close()

    def test_load_and_save_native_controls(self):
        self.settings.audio_capture_backend.selectItemAtIndex_(1)
        self.settings.asr_proxy_url.setStringValue_(
            "http://127.0.0.1:7890"
        )
        self.settings.translation_proxy_url.setStringValue_(
            "http://127.0.0.1:7891"
        )
        self.settings.translation_model.setStringValue_("updated-model")
        self.settings.translated_font.setIntegerValue_(22)
        self.settings.saveSettings_(None)

        preferences = self.store.load()
        self.assertEqual(preferences.audio_capture_backend, "blackhole")
        self.assertEqual(
            preferences.funasr_realtime_proxy_url,
            "http://127.0.0.1:7890",
        )
        self.assertEqual(
            preferences.translation_proxy_url,
            "http://127.0.0.1:7891",
        )
        self.assertEqual(preferences.model, "updated-model")
        self.assertEqual(preferences.translated_font_size, 22)
        self.assertTrue(self.saved[-1][1])

    def test_load_checks_key_presence_without_reading_secrets(self):
        self.assertEqual(self.credentials.get_calls, [])
        self.assertEqual(self.settings.asr_key.stringValue(), "")
        self.assertEqual(
            self.settings.asr_key.placeholderString(),
            SAVED_KEY_PLACEHOLDER,
        )
        self.assertEqual(
            self.settings.translation_key.placeholderString(),
            SAVED_KEY_PLACEHOLDER,
        )
        self.assertEqual(
            self.settings.asr_key_status.stringValue(),
            "",
        )
        self.assertEqual(
            self.settings.translation_key_status.stringValue(),
            "",
        )

    def test_saving_untouched_placeholders_does_not_write_keys(self):
        self.settings.saveSettings_(None)

        self.assertEqual(self.credentials.get_calls, [])
        self.assertEqual(self.credentials.save_calls, [])
        self.assertEqual(
            self.credentials.values["asr.dashscope"],
            "asr-secret",
        )
        self.assertEqual(
            self.credentials.values["translation.deepseek"],
            "translation-secret",
        )

    def test_eye_button_reads_and_rehides_key_on_demand(self):
        self.settings.toggleASRKeyVisibility_(None)

        self.assertEqual(
            self.credentials.get_calls,
            ["asr.dashscope"],
        )
        self.assertTrue(self.settings.asr_key.isHidden())
        self.assertFalse(self.settings.asr_key_revealed.isHidden())
        self.assertEqual(
            self.settings.asr_key_revealed.stringValue(),
            "asr-secret",
        )
        self.assertEqual(
            self.settings.asr_key_visibility.toolTip(),
            "Hide API key",
        )

        self.settings.toggleASRKeyVisibility_(None)

        self.assertFalse(self.settings.asr_key.isHidden())
        self.assertTrue(self.settings.asr_key_revealed.isHidden())
        self.assertEqual(
            self.settings.asr_key.stringValue(),
            "",
        )
        self.assertEqual(
            self.settings.asr_key.placeholderString(),
            SAVED_KEY_PLACEHOLDER,
        )
        self.assertEqual(
            self.settings.asr_key_revealed.stringValue(),
            "",
        )

    def test_clearing_a_revealed_key_removes_it_on_save(self):
        self.settings.toggleASRKeyVisibility_(None)
        self.settings.asr_key_revealed.setStringValue_("")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_key_revealed)
        )

        self.assertEqual(
            self.settings.asr_key_status.stringValue(),
            "Key will be removed when you save",
        )
        self.settings.saveSettings_(None)

        self.assertNotIn("asr.dashscope", self.credentials.values)
        self.assertEqual(
            self.credentials.delete_calls,
            ["asr.dashscope"],
        )
        self.assertEqual(self.settings.asr_key.placeholderString(), "")
        self.assertFalse(self.settings.asr_key_visibility.isEnabled())

    def test_provider_switch_only_checks_key_presence(self):
        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)

        self.assertEqual(self.credentials.get_calls, [])
        self.assertIn(
            "translation.google",
            self.credentials.exists_calls,
        )
        self.assertEqual(self.settings.translation_key.stringValue(), "")
        self.assertEqual(
            self.settings.translation_key.placeholderString(),
            "",
        )
        self.assertFalse(self.settings.translation_key_visibility.isEnabled())
        self.assertEqual(
            self.settings.translation_thinking.titleOfSelectedItem(),
            "Default",
        )
        self.assertTrue(self.settings.translation_thinking.isEnabled())

    def test_provider_thinking_defaults_and_drafts(self):
        self.settings.translation_thinking.selectItemAtIndex_(1)

        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)

        self.assertEqual(
            self.settings.translation_thinking.titleOfSelectedItem(),
            "Default",
        )
        self.assertEqual(
            self.settings._preferences_from_fields().translation_thinking,
            "auto",
        )

        self.settings.translation_thinking.selectItemAtIndex_(1)
        self.assertEqual(
            self.settings._preferences_from_fields().translation_thinking,
            "true",
        )

        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)
        self.assertEqual(
            self.settings.translation_thinking.titleOfSelectedItem(),
            "Default",
        )

        self.settings.translation_provider.selectItemWithTitle_("DeepSeek")
        self.settings.translationProviderChanged_(None)
        self.assertEqual(
            self.settings.translation_thinking.titleOfSelectedItem(),
            "Enabled",
        )

        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)
        self.assertEqual(
            self.settings.translation_thinking.titleOfSelectedItem(),
            "Enabled",
        )

    def test_provider_keys_remain_separate(self):
        self.settings.translation_key.setStringValue_("deepseek-updated")
        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)
        self.settings.translation_key.setStringValue_("gemini-updated")
        self.settings.saveSettings_(None)

        self.assertEqual(
            self.credentials.values["translation.deepseek"],
            "deepseek-updated",
        )
        self.assertEqual(
            self.credentials.values["translation.google"],
            "gemini-updated",
        )

    def test_display_slider_previews_without_persisting(self):
        before = self.store.load().translated_font_size
        self.settings.translated_font.setIntegerValue_(24)
        self.settings.background_opacity.setDoubleValue_(65)
        self.settings.previewDisplay_(None)

        self.assertEqual(self.store.load().translated_font_size, before)
        self.assertEqual(self.saved[-1][0].translated_font_size, 24)
        self.assertEqual(self.saved[-1][0].background_opacity, 0.65)
        self.assertEqual(
            self.settings.background_opacity_value.stringValue(),
            "65%",
        )
        self.assertFalse(self.saved[-1][1])

    def test_native_toolbar_switches_panes_and_resizes_window(self):
        item = self.settings.toolbar_items["settings.display"]
        self.settings.selectSettingsPane_(item)

        self.assertEqual(
            self.settings.current_pane_identifier,
            "settings.display",
        )
        self.assertEqual(
            self.settings.toolbar.selectedItemIdentifier(),
            "settings.display",
        )
        self.assertEqual(
            self.settings.tab_view.indexOfTabViewItem_(
                self.settings.tab_view.selectedTabViewItem()
            ),
            2,
        )
        self.assertEqual(self.settings.window.title(), "Display")
        self.assertAlmostEqual(
            self.settings.window.contentView().frame().size.height,
            self.settings._height_for_pane("settings.display"),
        )

    def test_advanced_settings_expand_and_resize_window(self):
        self.settings._select_pane(
            "settings.transcription",
            animate=False,
        )
        collapsed_height = (
            self.settings.window.contentView().frame().size.height
        )
        advanced = self.settings.advanced_views[
            "settings.transcription"
        ]
        self.assertTrue(advanced.isHidden())

        self.settings.toggleAdvanced_(
            self.settings.advanced_buttons["settings.transcription"]
        )

        self.assertFalse(advanced.isHidden())
        self.assertGreater(
            self.settings.window.contentView().frame().size.height,
            collapsed_height,
        )
        self.assertEqual(
            self.settings.advanced_buttons[
                "settings.transcription"
            ].toolTip(),
            "Hide advanced settings",
        )

    def test_custom_provider_shows_inline_base_url_and_model(self):
        self.settings._select_pane(
            "settings.translation",
            animate=False,
        )
        advanced = self.settings.advanced_views["settings.translation"]
        self.assertTrue(advanced.isHidden())
        self.assertTrue(self.settings.translation_base_url_group.isHidden())
        self.assertFalse(self.settings.translation_model_preset.isHidden())
        self.assertTrue(self.settings.translation_model.isHidden())

        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)

        self.assertTrue(advanced.isHidden())
        self.assertFalse(self.settings.translation_base_url_group.isHidden())
        self.assertTrue(self.settings.translation_model_preset.isHidden())
        self.assertFalse(self.settings.translation_model.isHidden())
        self.assertEqual(self.settings.translation_base_url.stringValue(), "")

    def test_display_has_no_advanced_section(self):
        self.assertNotIn("settings.display", self.settings.advanced_views)
        self.assertEqual(
            self.settings.asr_test_button.title(),
            "Test Connection",
        )
        self.assertEqual(
            self.settings.translation_test_button.title(),
            "Test Connection",
        )

    def test_settings_panes_scroll_when_content_exceeds_screen(self):
        for scroll_view in self.settings.pane_scroll_views.values():
            self.assertTrue(scroll_view.hasVerticalScroller())
            self.assertTrue(scroll_view.autohidesScrollers())

    def test_api_guide_buttons_open_official_pages(self):
        self.assertEqual(
            self.settings.asr_china_guide_button.title(),
            "China Guide",
        )
        self.assertEqual(
            self.settings.asr_international_guide_button.title(),
            "International Guide",
        )

        with patch(
            "ui_macos.settings_window._open_external_url"
        ) as open_url:
            self.settings.openChinaAPIKeyGuide_(None)
            self.settings.openInternationalAPIKeyGuide_(None)

        self.assertEqual(
            open_url.call_args_list,
            [
                call(FUNASR_API_KEY_GUIDES["china"]),
                call(FUNASR_API_KEY_GUIDES["international"]),
            ],
        )

    def test_transcription_region_selects_fixed_endpoint(self):
        self.assertFalse(hasattr(self.settings, "asr_url"))
        self.assertEqual(
            self.settings.asr_region.titleOfSelectedItem(),
            "China (Beijing)",
        )

        self.settings.asr_region.selectItemAtIndex_(1)

        self.assertEqual(
            self.settings._preferences_from_fields().funasr_realtime_ws_url,
            FUNASR_ENDPOINTS["international"],
        )

    def test_translation_primary_fields_use_full_width_layout(self):
        for control in (
            self.settings.asr_region,
            self.settings.asr_model_preset,
            self.settings.asr_model,
            self.settings.asr_proxy_url,
            self.settings.translation_provider,
            self.settings.translation_base_url,
            self.settings.translation_model_preset,
            self.settings.translation_model,
            self.settings.target_language,
            self.settings.translation_key_control,
            self.settings.translation_proxy_url,
        ):
            self.assertGreaterEqual(
                control.fittingSize().width,
                PANE_CONTENT_WIDTH,
            )

    def test_form_columns_fill_pane_width(self):
        self.assertEqual(
            FORM_LABEL_WIDTH + FORM_COLUMN_SPACING + CONTROL_WIDTH,
            PANE_CONTENT_WIDTH,
        )

    def test_full_width_credential_fields_leave_room_for_eye_button(self):
        self.settings.asr_key_control.layoutSubtreeIfNeeded()

        self.assertEqual(
            self.settings.asr_key_revealed.frame().size.width,
            PANE_CONTENT_WIDTH - 30,
        )

    def test_interface_language_switches_immediately_and_persists(self):
        self.settings.target_language.setStringValue_("Japanese")
        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)
        self.settings.interface_language_popup.selectItemAtIndex_(1)

        self.settings.interfaceLanguageChanged_(None)

        self.assertEqual(self.settings.interface_language, "zh")
        self.assertEqual(
            self.settings.store.interface_language(),
            "zh",
        )
        self.assertEqual(self.settings.window.title(), "识别")
        self.assertEqual(self.settings.save_button.title(), "保存")
        self.assertEqual(
            self.settings.toolbar_items[
                "settings.translation"
            ].label(),
            "翻译",
        )
        self.assertEqual(
            self.settings.asr_china_guide_button.title(),
            "国内申请教程",
        )
        self.assertEqual(
            self.settings.translation_provider.itemTitleAtIndex_(2),
            "自定义",
        )
        self.assertEqual(
            self.settings.translation_provider.itemTitleAtIndex_(1),
            "Gemini",
        )
        self.assertEqual(
            self.settings.translation_thinking.itemTitleAtIndex_(0),
            "关闭",
        )
        self.assertEqual(
            self.settings.translation_thinking.itemTitleAtIndex_(2),
            "默认",
        )
        self.assertEqual(
            self.settings.asr_region.itemTitleAtIndex_(0),
            "中国（北京）",
        )
        self.assertEqual(
            self.settings.asr_region.itemTitleAtIndex_(1),
            "国际（新加坡）",
        )
        self.assertEqual(
            self.settings.audio_capture_backend.itemTitleAtIndex_(0),
            "原生系统音频",
        )
        self.assertEqual(
            self.settings.audio_capture_backend.itemTitleAtIndex_(1),
            "BlackHole 兼容模式",
        )
        self.assertEqual(
            self.settings.asr_key_status.stringValue(),
            "",
        )
        self.assertEqual(
            self.settings.target_language.stringValue(),
            "Japanese",
        )
        self.assertEqual(
            self.settings._preferences_from_fields().translation_provider,
            "google",
        )

    def test_text_inputs_use_rounded_bezels(self):
        for field in (
            self.settings.asr_key,
            self.settings.asr_key_revealed,
            self.settings.asr_model,
            self.settings.asr_proxy_url,
            self.settings.source_language,
            self.settings.max_silence,
            self.settings.translation_key,
            self.settings.translation_key_revealed,
            self.settings.translation_base_url,
            self.settings.translation_proxy_url,
            self.settings.translation_model,
            self.settings.target_language,
            self.settings.temperature,
        ):
            self.assertEqual(
                field.bezelStyle(),
                NSTextFieldRoundedBezel,
            )

    def test_form_controls_use_consistent_font_size(self):
        for control in (
            self.settings.asr_key,
            self.settings.asr_key_revealed,
            self.settings.asr_model,
            self.settings.asr_proxy_url,
            self.settings.source_language,
            self.settings.max_silence,
            self.settings.translation_key,
            self.settings.translation_key_revealed,
            self.settings.translation_base_url,
            self.settings.translation_proxy_url,
            self.settings.translation_model,
            self.settings.target_language,
            self.settings.temperature,
            self.settings.asr_region,
            self.settings.translation_provider,
            self.settings.translation_thinking,
            self.settings.advanced_buttons["settings.transcription"],
            self.settings.advanced_buttons["settings.translation"],
        ):
            self.assertEqual(
                control.font().pointSize(),
                CONTROL_FONT_SIZE,
            )

    def test_switching_panes_clears_text_input_focus(self):
        self.settings.window.makeKeyAndOrderFront_(None)
        self.assertTrue(
            self.settings.window.makeFirstResponder_(
                self.settings.source_language
            )
        )

        self.settings._select_pane(
            "settings.translation",
            animate=False,
        )

        self.assertIs(
            self.settings.window.firstResponder(),
            self.settings.window,
        )

    def test_show_preserves_unsaved_fields_when_window_is_visible(self):
        self.settings.window.makeKeyAndOrderFront_(None)
        self.settings.asr_model.setStringValue_("unsaved-model")

        self.settings.show()

        self.assertEqual(
            self.settings.asr_model.stringValue(),
            "unsaved-model",
        )

    def test_translation_test_passes_thinking_setting(self):
        self.settings.translation_proxy_url.setStringValue_(
            "http://127.0.0.1:7890"
        )
        with (
            patch(
                "ui_macos.settings_window.test_translation_connection",
                return_value="测试成功",
            ) as test_connection,
            patch("ui_macos.settings_window.threading.Thread") as thread,
            patch(
                "ui_macos.settings_window.AppHelper.callAfter",
                side_effect=lambda callback, *args: callback(*args),
            ),
        ):
            self.settings.testTranslation_(None)
            thread.call_args.kwargs["target"]()

        self.assertFalse(
            test_connection.call_args.kwargs["thinking"]
        )
        self.assertEqual(
            test_connection.call_args.kwargs["proxy_url"],
            "http://127.0.0.1:7890",
        )
        self.assertEqual(
            self.settings.translation_test_result.stringValue(),
            "测试成功",
        )

    def test_asr_test_passes_proxy_setting(self):
        self.settings.asr_proxy_url.setStringValue_(
            "http://127.0.0.1:7890"
        )
        with (
            patch(
                "ui_macos.settings_window.test_funasr_connection",
                return_value="API key accepted",
            ) as test_connection,
            patch("ui_macos.settings_window.threading.Thread") as thread,
            patch(
                "ui_macos.settings_window.AppHelper.callAfter",
                side_effect=lambda callback, *args: callback(*args),
            ),
        ):
            self.settings.testASR_(None)
            thread.call_args.kwargs["target"]()

        self.assertEqual(
            test_connection.call_args.kwargs["proxy_url"],
            "http://127.0.0.1:7890",
        )
        self.assertEqual(
            self.settings.asr_test_result.stringValue(),
            "API key accepted",
        )

    def test_invalid_proxy_is_rejected_in_selected_language(self):
        self.settings.interface_language = "zh"
        self.settings.asr_proxy_url.setStringValue_("socks5://127.0.0.1:7890")

        self.settings.saveSettings_(None)

        self.assertEqual(
            self.settings.status_label.stringValue(),
            "语音识别代理必须是 HTTP 地址，例如 http://127.0.0.1:7890",
        )

    def test_closing_window_reverts_unsaved_display_preview(self):
        self.settings.translated_font.setIntegerValue_(26)
        self.settings.previewDisplay_(None)
        self.assertEqual(self.saved[-1][0].translated_font_size, 26)
        self.assertFalse(self.saved[-1][1])

        self.settings.windowWillClose_(None)

        self.assertEqual(
            self.saved[-1][0].translated_font_size,
            self.store.load().translated_font_size,
        )
        self.assertFalse(self.saved[-1][1])

    def test_non_numeric_silence_and_temperature_are_rejected(self):
        self.settings.max_silence.setStringValue_("abc")
        self.settings.saveSettings_(None)
        self.assertIn("Max silence", self.settings.status_label.stringValue())

        self.settings.max_silence.setStringValue_("0")
        self.settings.temperature.setStringValue_("not-a-number")
        self.settings.saveSettings_(None)
        self.assertIn("Temperature", self.settings.status_label.stringValue())

    def test_custom_provider_drafts_survive_switching_providers(self):
        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)
        self.settings.translation_base_url.setStringValue_(
            "https://custom.example/v1"
        )
        self.settings.translation_model.setStringValue_("my-custom-llm")

        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)
        self.assertEqual(
            self.settings.translation_model.stringValue(),
            "gemini-helium",
        )

        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)
        self.assertEqual(
            self.settings.translation_base_url.stringValue(),
            "https://custom.example/v1",
        )
        self.assertEqual(
            self.settings.translation_model.stringValue(),
            "my-custom-llm",
        )

    def test_disabling_translation_allows_saving_without_model(self):
        self.settings.translation_enabled.setState_(0)
        self.settings.translationEnabledChanged_(None)
        self.settings.translation_model.setStringValue_("")
        self.assertFalse(self.settings.translation_model.isEnabled())

        self.settings.saveSettings_(None)
        self.assertFalse(self.store.load().translation_enabled)

    def test_translation_test_is_not_blocked_by_invalid_asr_fields(self):
        self.settings.asr_proxy_url.setStringValue_("invalid-proxy")
        with (
            patch(
                "ui_macos.settings_window.test_translation_connection",
                return_value="你好",
            ) as test_connection,
            patch("ui_macos.settings_window.threading.Thread") as thread,
            patch(
                "ui_macos.settings_window.AppHelper.callAfter",
                side_effect=lambda callback, *args: callback(*args),
            ),
        ):
            self.settings.testTranslation_(None)
            thread.call_args.kwargs["target"]()

        test_connection.assert_called_once()
        self.assertEqual(
            self.settings.translation_test_result.stringValue(),
            "你好",
        )

    def test_asr_preset_toggles_semantic_punctuation_and_vad_model(self):
        self.settings.asr_model_preset.selectItemAtIndex_(0)  # qwen-audio-3.1
        self.settings.asrPresetChanged_(None)
        self.assertTrue(self.settings.asr_model.isHidden())
        self.assertFalse(self.settings.semantic_punctuation.isEnabled())
        self.assertTrue(self.settings.vad_model_popup.isEnabled())
        self.assertTrue(self.settings.max_silence.isEnabled())

        self.settings.asr_model_preset.selectItemAtIndex_(1)  # custom
        self.settings.asrPresetChanged_(None)
        self.assertFalse(self.settings.asr_model.isHidden())
        self.assertTrue(
            self.settings.advanced_views["settings.transcription"].isHidden()
        )
        self.settings.asr_model.setStringValue_("fun-asr-realtime")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_model)
        )
        self.assertTrue(self.settings.semantic_punctuation.isEnabled())
        self.assertFalse(self.settings.vad_model_popup.isEnabled())
        self.assertFalse(self.settings.max_silence.isEnabled())

    def test_workspace_id_resolves_dedicated_endpoint(self):
        self.settings.asr_workspace_id.setStringValue_("ws-team01")
        prefs = self.settings._preferences_from_fields()
        self.assertEqual(
            prefs.funasr_realtime_ws_url,
            "wss://ws-team01.cn-beijing.maas.aliyuncs.com/api-ws/v1/inference",
        )
        self.assertTrue(self.settings.asr_key_status.isHidden())

    def test_custom_provider_requires_base_url(self):
        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)
        self.settings.translation_base_url.setStringValue_("")
        self.settings.translation_model.setStringValue_("my-model")

        self.settings.saveSettings_(None)
        self.assertIn("Base URL", self.settings.status_label.stringValue())

    def test_duplicate_target_app_names_preserve_distinct_bundle_ids(self):
        apps = [
            ("com.example.alpha", "Electron"),
            ("com.example.beta", "Electron"),
            ("com.apple.Safari", "Safari"),
        ]
        with patch(
            "ui_macos.settings_window.list_capturable_applications",
            return_value=apps,
        ):
            self.settings._populate_target_apps("com.example.beta")

        self.assertEqual(self.settings.target_app_popup.numberOfItems(), 4)
        self.assertEqual(
            self.settings._selected_target_app_bundle_id(),
            "com.example.beta",
        )
        self.settings.target_app_popup.selectItemAtIndex_(1)
        self.assertEqual(
            self.settings._selected_target_app_bundle_id(),
            "com.example.alpha",
        )

    def test_disabled_fields_do_not_block_saving(self):
        # Disabled translation ignores invalid temperature/proxy and keeps saved config
        before_temp = self.store.load().translation_temperature
        self.settings.temperature.setStringValue_("not-a-number")
        self.settings.translation_proxy_url.setStringValue_("socks5://bad")
        self.settings.translation_enabled.setState_(0)
        self.settings.translationEnabledChanged_(None)

        self.settings.saveSettings_(None)
        saved = self.store.load()
        self.assertFalse(saved.translation_enabled)
        self.assertEqual(saved.translation_temperature, before_temp)

        # Disabled max_silence (custom FunASR + semantic punctuation on) ignores invalid text
        self.settings.asr_model_preset.selectItemAtIndex_(1)  # custom
        self.settings.asrPresetChanged_(None)
        self.settings.asr_model.setStringValue_("fun-asr-realtime")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_model)
        )
        self.settings.max_silence.setStringValue_("invalid")
        self.settings.saveSettings_(None)
        self.assertEqual(
            self.store.load().funasr_realtime_model,
            "fun-asr-realtime",
        )

    def test_qwen_hides_semantic_punctuation_and_funasr_hides_vad_model(self):
        self.settings.asr_model_preset.selectItemAtIndex_(0)
        self.settings.asrPresetChanged_(None)
        self.assertTrue(self.settings.semantic_punctuation.isHidden())
        self.assertFalse(
            self.settings.transcription_advanced_rows[
                "transcription.vad_model"
            ].isHidden()
        )

        self.settings.asr_model_preset.selectItemAtIndex_(1)
        self.settings.asrPresetChanged_(None)
        self.settings.asr_model.setStringValue_("fun-asr-realtime")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_model)
        )
        self.assertFalse(self.settings.semantic_punctuation.isHidden())
        self.assertTrue(
            self.settings.transcription_advanced_rows[
                "transcription.vad_model"
            ].isHidden()
        )

    def test_translation_model_presets_and_gemini_reasoning_effort(self):
        # DeepSeek defaults to deepseek-flash with inline input hidden
        self.assertEqual(
            self.settings.translation_model.stringValue(),
            "deepseek-flash",
        )
        self.assertTrue(self.settings.translation_model.isHidden())

        # Switching DeepSeek preset to deepseek-v4-pro updates model cleanly
        self.settings.translation_model_preset.selectItemAtIndex_(1)
        self.settings.translationModelPresetChanged_(None)
        self.assertEqual(
            self.settings.translation_model.stringValue(),
            "deepseek-v4-pro",
        )
        self.assertTrue(self.settings.translation_model.isHidden())

        # Switching DeepSeek preset to custom reveals inline input
        self.settings.translation_model_preset.selectItemAtIndex_(2)
        self.settings.translationModelPresetChanged_(None)
        self.assertFalse(self.settings.translation_model.isHidden())

        # Gemini defaults to gemini-helium with minimal reasoning_effort
        self.settings.translation_provider.selectItemWithTitle_("Gemini")
        self.settings.translationProviderChanged_(None)
        self.assertEqual(
            self.settings.translation_model.stringValue(),
            "gemini-helium",
        )
        self.assertTrue(self.settings.translation_model.isHidden())
        prefs = self.settings._preferences_from_fields()
        self.assertEqual(
            prefs.translation_extra_body_json,
            '{"reasoning_effort": "minimal"}',
        )

        # Custom Gemini model that does not support minimal omits minimal extra_body
        self.settings.translation_model_preset.selectItemAtIndex_(1)
        self.settings.translationModelPresetChanged_(None)
        self.assertFalse(self.settings.translation_model.isHidden())
        self.settings.translation_model.setStringValue_("gemini-4-neon")
        prefs_neon = self.settings._preferences_from_fields()
        self.assertEqual(prefs_neon.model, "gemini-4-neon")
        self.assertEqual(prefs_neon.translation_extra_body_json, "")

    def test_stale_connection_test_callback_is_ignored(self):
        scheduled = []
        with (
            patch(
                "ui_macos.settings_window.test_translation_connection",
                return_value="旧结果",
            ),
            patch("ui_macos.settings_window.threading.Thread") as thread,
            patch(
                "ui_macos.settings_window.AppHelper.callAfter",
                side_effect=lambda cb, *args: scheduled.append((cb, args)),
            ),
        ):
            self.settings.testTranslation_(None)
            worker = thread.call_args.kwargs["target"]

            # Disable translation before worker finishes
            self.settings.translation_enabled.setState_(0)
            self.settings.translationEnabledChanged_(None)
            worker()

        self.assertEqual(len(scheduled), 1)
        for cb, args in scheduled:
            cb(*args)

        self.assertEqual(
            self.settings.translation_test_result.stringValue(),
            "",
        )
        self.assertFalse(self.settings.translation_test_button.isEnabled())

    def test_editing_api_key_invalidates_inflight_connection_test(self):
        scheduled = []
        with (
            patch(
                "ui_macos.settings_window.test_funasr_connection",
                return_value="Connected (qwen-audio-3.1-asr-flash-streaming)",
            ),
            patch("ui_macos.settings_window.threading.Thread") as thread,
            patch(
                "ui_macos.settings_window.AppHelper.callAfter",
                side_effect=lambda cb, *args: scheduled.append((cb, args)),
            ),
        ):
            self.settings.testASR_(None)
            worker = thread.call_args.kwargs["target"]
            self.settings.asr_key.setStringValue_("new-key")
            self.settings.controlTextDidChange_(
                FakeTextNotification(self.settings.asr_key)
            )
            worker()

        self.assertEqual(len(scheduled), 1)
        for cb, args in scheduled:
            cb(*args)
        self.assertEqual(self.settings.asr_test_result.stringValue(), "")

    def test_legacy_custom_base_url_is_revealed_and_not_hidden(self):
        self.defaults.values["translation.provider"] = "deepseek"
        self.defaults.values["translation.base_url"] = (
            "https://legacy-relay.example/v1"
        )
        self.settings._load()
        self.assertFalse(self.settings.translation_base_url_group.isHidden())
        self.assertEqual(
            self.settings.translation_base_url.stringValue(),
            "https://legacy-relay.example/v1",
        )

    def test_switching_from_gemini_to_custom_does_not_inherit_gemini_extra_body(self):
        self.defaults.values["translation.provider"] = "google"
        self.defaults.values["translation.model"] = "gemini-helium"
        self.defaults.values["translation.extra_body_json"] = (
            '{"reasoning_effort": "minimal"}'
        )
        self.settings._load()
        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)
        self.settings.translation_base_url.setStringValue_(
            "https://custom.example/v1"
        )
        self.settings.translation_model.setStringValue_("my-model")

        prefs = self.settings._preferences_from_fields()
        self.assertEqual(prefs.translation_extra_body_json, "")

    def test_card_and_footer_horizontal_edges_align(self):
        self.settings._select_pane("settings.transcription", animate=False)
        root = self.settings.window.contentView()
        root.layoutSubtreeIfNeeded()
        card = self.settings.pane_contents[
            "settings.transcription"
        ].arrangedSubviews()[0]
        card_r = card.convertRect_toView_(card.bounds(), root)
        save_r = self.settings.save_button.alignmentRectForFrame_(
            self.settings.save_button.convertRect_toView_(
                self.settings.save_button.bounds(),
                root,
            )
        )
        self.assertAlmostEqual(
            card_r.origin.x + card_r.size.width,
            save_r.origin.x + save_r.size.width,
            places=1,
        )

    def test_multiline_glossary_saves_and_reloads(self):
        glossary = "AI lecture\nKeep KV Cache, RLHF, LoRA in English"
        self.settings._set_custom_prompt_value(glossary)
        self.settings.saveSettings_(None)
        self.assertEqual(self.store.load().translation_custom_prompt, glossary)

        self.settings._load()
        self.assertEqual(self.settings._custom_prompt_value(), glossary)

    def test_saving_with_translation_disabled_does_not_overwrite_saved_api_key(self):
        # Configure custom provider A with key A
        self.settings.translation_provider.selectItemWithTitle_("Custom")
        self.settings.translationProviderChanged_(None)
        self.settings.translation_base_url.setStringValue_(
            "https://service-a.example/v1"
        )
        self.settings.translation_model.setStringValue_("model-a")
        self.settings.translation_key.setStringValue_("key-service-a")
        self.settings.saveSettings_(None)
        self.assertEqual(
            self.store.load().api_base_url,
            "https://service-a.example/v1",
        )
        self.assertEqual(self.store.translation_key("custom"), "key-service-a")

        # Edit fields for service B, then disable translation and save
        self.settings.translation_base_url.setStringValue_(
            "https://service-b.example/v1"
        )
        self.settings.translation_key.setStringValue_("key-service-b")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.translation_key)
        )
        self.settings.translation_enabled.setState_(0)
        self.settings.translationEnabledChanged_(None)
        self.settings.saveSettings_(None)

        # Stored URL and key must still belong to service A (no B-key + A-URL mix)
        self.assertEqual(
            self.store.load().api_base_url,
            "https://service-a.example/v1",
        )
        self.assertEqual(self.store.translation_key("custom"), "key-service-a")

    def test_editing_endpoint_or_proxy_invalidates_connection_test_state(self):
        self.settings.asr_test_result.setStringValue_("Connected")
        asr_gen = self.settings.asr_test_generation
        self.settings.asr_workspace_id.setStringValue_("ws-new")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_workspace_id)
        )
        self.assertEqual(self.settings.asr_test_generation, asr_gen + 1)
        self.assertEqual(self.settings.asr_test_result.stringValue(), "")

        self.settings.asr_test_result.setStringValue_("Connected")
        self.settings.asr_proxy_url.setStringValue_("http://127.0.0.1:8888")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_proxy_url)
        )
        self.assertEqual(self.settings.asr_test_generation, asr_gen + 2)
        self.assertEqual(self.settings.asr_test_result.stringValue(), "")

        self.settings.translation_test_result.setStringValue_("Connected")
        tr_gen = self.settings.translation_test_generation
        self.settings.translation_base_url.setStringValue_(
            "https://other.example/v1"
        )
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.translation_base_url)
        )
        self.assertEqual(self.settings.translation_test_generation, tr_gen + 1)
        self.assertEqual(
            self.settings.translation_test_result.stringValue(),
            "",
        )

        self.settings.translation_test_result.setStringValue_("Connected")
        self.settings.translation_proxy_url.setStringValue_(
            "http://127.0.0.1:9999"
        )
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.translation_proxy_url)
        )
        self.assertEqual(self.settings.translation_test_generation, tr_gen + 2)
        self.assertEqual(
            self.settings.translation_test_result.stringValue(),
            "",
        )

    def test_cleared_revealed_key_does_not_fallback_to_saved_key_in_connection_test(self):
        # Reveal ASR key and clear it -> testASR_ must not use the old saved key
        self.settings.toggleASRKeyVisibility_(None)
        self.settings.asr_key_revealed.setStringValue_("")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.asr_key_revealed)
        )
        with patch("ui_macos.settings_window.test_funasr_connection") as mock_asr:
            self.settings.testASR_(None)
        mock_asr.assert_not_called()
        self.assertEqual(
            self.settings.asr_test_result.stringValue(),
            self.settings._t("common.enter_api_key"),
        )

        # Reveal translation key and clear it -> testTranslation_ must not use old key
        self.settings.toggleTranslationKeyVisibility_(None)
        self.settings.translation_key_revealed.setStringValue_("")
        self.settings.controlTextDidChange_(
            FakeTextNotification(self.settings.translation_key_revealed)
        )
        with patch(
            "ui_macos.settings_window.test_translation_connection"
        ) as mock_tr:
            self.settings.testTranslation_(None)
        mock_tr.assert_not_called()
        self.assertEqual(
            self.settings.translation_test_result.stringValue(),
            self.settings._t("common.enter_api_key"),
        )

    def test_asr_connection_success_localizes_in_chinese(self):
        self.settings.interface_language = "zh"
        model = self.settings.asr_model.stringValue().strip()
        with (
            patch(
                "ui_macos.settings_window.test_funasr_connection",
                return_value=f"Connected ({model})",
            ),
            patch("ui_macos.settings_window.threading.Thread") as thread,
            patch(
                "ui_macos.settings_window.AppHelper.callAfter",
                side_effect=lambda cb, *args: cb(*args),
            ),
        ):
            self.settings.testASR_(None)
            thread.call_args.kwargs["target"]()

        self.assertEqual(
            self.settings.asr_test_result.stringValue(),
            f"已连接（{model}）",
        )


if __name__ == "__main__":
    unittest.main()
