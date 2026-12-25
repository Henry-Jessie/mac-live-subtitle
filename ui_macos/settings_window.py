import json
import threading
from dataclasses import replace

import objc
from AppKit import (
    NSAppearanceNameDarkAqua,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSBox,
    NSBoxSeparator,
    NSButton,
    NSColor,
    NSControlStateValueOn,
    NSFont,
    NSFontAttributeName,
    NSFontWeightMedium,
    NSFontWeightSemibold,
    NSForegroundColorAttributeName,
    NSGridCellPlacementCenter,
    NSGridCellPlacementTop,
    NSGridView,
    NSImage,
    NSImageLeading,
    NSImageSymbolConfiguration,
    NSLayoutAttributeLeading,
    NSLayoutConstraint,
    NSLineBreakByWordWrapping,
    NSMakeRect,
    NSMakeSize,
    NSMenuItem,
    NSNoBorder,
    NSNoTabsNoBorder,
    NSPopUpButton,
    NSRightTextAlignment,
    NSScreen,
    NSScrollView,
    NSSecureTextField,
    NSSlider,
    NSStackView,
    NSStackViewDistributionFill,
    NSSwitch,
    NSTabView,
    NSTabViewItem,
    NSTextField,
    NSTextFieldRoundedBezel,
    NSTextView,
    NSToolbar,
    NSToolbarDisplayModeIconAndLabel,
    NSToolbarFlexibleSpaceItemIdentifier,
    NSToolbarItem,
    NSToolbarSizeModeRegular,
    NSUserInterfaceLayoutOrientationHorizontal,
    NSUserInterfaceLayoutOrientationVertical,
    NSView,
    NSViewWidthSizable,
    NSWindow,
    NSWindowStyleMaskClosable,
    NSWindowStyleMaskTitled,
    NSWindowToolbarStylePreference,
    NSWorkspace,
)
from Foundation import (
    NSAttributedString,
    NSEdgeInsets,
    NSMutableAttributedString,
    NSObject,
    NSURL,
)
from PyObjCTools import AppHelper

from core.asr_models import (
    DASHSCOPE_MODEL_PRESETS,
    DASHSCOPE_REGIONS,
    DASHSCOPE_SHARED_ENDPOINTS,
    DASHSCOPE_VAD_MODELS,
    normalize_workspace_id,
    parse_dashscope_ws_url,
    resolve_dashscope_ws_url,
    supports_semantic_punctuation,
    supports_vad_model,
)
from core.audio_capture import list_capturable_applications
from core.connection_tests import (
    test_funasr_connection,
    test_translation_connection,
)
from core.export import DISPLAY_MODES
from core.proxy import normalize_http_proxy
from core.urls import is_local_url
from ui_macos.settings_localization import (
    INTERFACE_LANGUAGES,
    INTERFACE_LANGUAGE_TITLES,
    settings_text,
)


TRANSLATION_PROVIDERS = {
    "DeepSeek": {
        "id": "deepseek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-flash",
        "models": ("deepseek-flash", "deepseek-v4-pro", "custom"),
        "extra_body": "",
    },
    "Gemini": {
        "id": "google",
        "base_url": (
            "https://generativelanguage.googleapis.com/v1beta/openai/"
        ),
        "model": "gemini-helium",
        "models": ("gemini-helium", "custom"),
        "extra_body": '{"reasoning_effort": "minimal"}',
    },
    "Custom": {
        "id": "custom",
        "base_url": "",
        "model": "",
        "models": (),
        "extra_body": "",
    },
}
_GEMINI_MINIMAL_REASONING_MODELS = {
    "gemini-helium",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
}


def _provider_extra_body(
    provider_title: str,
    model: str,
    fallback: str,
) -> str:
    if provider_title == "Custom":
        return fallback
    if provider_title == "Gemini":
        if (model or "").strip().lower() in _GEMINI_MINIMAL_REASONING_MODELS:
            return '{"reasoning_effort": "minimal"}'
        return ""
    return TRANSLATION_PROVIDERS[provider_title]["extra_body"]
PROVIDER_TITLES = {
    values["id"]: title
    for title, values in TRANSLATION_PROVIDERS.items()
}
PROVIDER_ORDER = tuple(TRANSLATION_PROVIDERS)
PROVIDER_TITLE_KEYS = {
    "DeepSeek": "provider.deepseek",
    "Gemini": "provider.gemini",
    "Custom": "provider.custom",
}
THINKING_OPTIONS = ("false", "true", "auto")
THINKING_DEFAULTS = {
    "deepseek": "false",
    "google": "auto",
    "custom": "auto",
}
THINKING_TITLE_KEYS = {
    "false": "thinking.false",
    "true": "thinking.true",
    "auto": "thinking.auto",
}
FUNASR_API_KEY_GUIDES = {
    "china": "https://help.aliyun.com/zh/model-studio/get-api-key",
    "international": (
        "https://www.alibabacloud.com/help/en/model-studio/get-api-key"
    ),
}
FUNASR_ENDPOINTS = dict(DASHSCOPE_SHARED_ENDPOINTS)
FUNASR_REGION_ORDER = DASHSCOPE_REGIONS
FUNASR_REGION_TITLE_KEYS = {
    "china": "transcription.region_china",
    "international": "transcription.region_international",
}
ASR_PRESET_ORDER = DASHSCOPE_MODEL_PRESETS
ASR_PRESET_TITLE_KEYS = {
    model: f"asr_preset.{model}" for model in ASR_PRESET_ORDER
}
VAD_MODEL_ORDER = DASHSCOPE_VAD_MODELS
VAD_MODEL_TITLE_KEYS = {
    "": "vad_model.default",
    "far_field_meeting_16k": "vad_model.far_field_meeting_16k",
    "near_meeting_16k": "vad_model.near_meeting_16k",
}
AUDIO_CAPTURE_BACKENDS = ("native", "blackhole")
AUDIO_CAPTURE_TITLE_KEYS = {
    "native": "audio.native",
    "blackhole": "audio.blackhole",
}
DISPLAY_MODE_TITLE_KEYS = {
    mode: f"display_mode.{mode}" for mode in DISPLAY_MODES
}
SAVED_KEY_PLACEHOLDER = "••••••••••••"
CONTROL_FONT_SIZE = 13
FORM_LABEL_WIDTH = 150
PANE_CONTENT_WIDTH = 560
FORM_COLUMN_SPACING = 16
CONTROL_WIDTH = (
    PANE_CONTENT_WIDTH - FORM_LABEL_WIDTH - FORM_COLUMN_SPACING
)
CARD_HORIZONTAL_PADDING = 16
CARD_VERTICAL_PADDING = 14
CARD_BORDER_WIDTH = 1
CARD_OUTER_WIDTH = (
    PANE_CONTENT_WIDTH + CARD_HORIZONTAL_PADDING * 2 + CARD_BORDER_WIDTH * 2
)
WINDOW_WIDTH = 648
CARD_SIDE_MARGIN = (WINDOW_WIDTH - CARD_OUTER_WIDTH) // 2
TAB_TOP_INSET = 8
TAB_FOOTER_GAP = 8
FOOTER_HEIGHT = 52
PANE_CONTENT_INSET = 16
MIN_SETTINGS_HEIGHT = 340
SETTINGS_PANES = {
    "settings.transcription": {
        "title_key": "pane.transcription.title",
        "symbol": "waveform",
        "description_key": "pane.transcription.description",
        "index": 0,
    },
    "settings.translation": {
        "title_key": "pane.translation.title",
        "symbol": "character.bubble",
        "description_key": "pane.translation.description",
        "index": 1,
    },
    "settings.display": {
        "title_key": "pane.display.title",
        "symbol": "textformat.size",
        "description_key": "pane.display.description",
        "index": 2,
    },
}


def _label(text: str):
    label = NSTextField.labelWithString_(text)
    label.setFont_(NSFont.systemFontOfSize_(CONTROL_FONT_SIZE))
    label.setTextColor_(NSColor.labelColor())
    return label


def _form_label(text: str):
    label = _label(text)
    label.setAlignment_(NSRightTextAlignment)
    label.setTextColor_(NSColor.secondaryLabelColor())
    label.widthAnchor().constraintEqualToConstant_(FORM_LABEL_WIDTH).setActive_(
        True
    )
    return label


def _section_title(text: str):
    label = NSTextField.labelWithString_(text)
    label.setFont_(
        NSFont.systemFontOfSize_weight_(13, NSFontWeightSemibold)
    )
    label.setTextColor_(NSColor.labelColor())
    return label


def _body_label(text: str, *, width: int = PANE_CONTENT_WIDTH):
    label = NSTextField.wrappingLabelWithString_(text)
    label.setFont_(NSFont.systemFontOfSize_(12))
    label.setTextColor_(NSColor.secondaryLabelColor())
    label.setPreferredMaxLayoutWidth_(width)
    return label


def _open_external_url(url: str) -> None:
    NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(url))


def _text_field(placeholder: str = "", *, width: int = CONTROL_WIDTH):
    field = NSTextField.alloc().initWithFrame_(NSMakeRect(0, 0, width, 24))
    field.setBezelStyle_(NSTextFieldRoundedBezel)
    field.setFont_(NSFont.systemFontOfSize_(CONTROL_FONT_SIZE))
    field.setPlaceholderString_(placeholder)
    field.widthAnchor().constraintEqualToConstant_(width).setActive_(True)
    return field


def _secure_field(*, width: int = CONTROL_WIDTH):
    field = NSSecureTextField.alloc().initWithFrame_(
        NSMakeRect(0, 0, width, 24)
    )
    field.setBezelStyle_(NSTextFieldRoundedBezel)
    field.setFont_(NSFont.systemFontOfSize_(CONTROL_FONT_SIZE))
    return field


def _credential_control(target, action, *, width: int = CONTROL_WIDTH):
    field_width = width - 30
    secure = _secure_field(width=field_width)
    revealed = _text_field(width=field_width)
    secure.setDelegate_(target)
    revealed.setDelegate_(target)
    revealed.setHidden_(True)

    image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(
        "eye",
        "Show API key",
    )
    visibility = NSButton.buttonWithImage_target_action_(
        image,
        target,
        action,
    )
    visibility.setBordered_(False)
    visibility.setToolTip_("Show API key")
    visibility.setAccessibilityLabel_("Show API key")

    field_row = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, width, 24))
    for control in (secure, revealed, visibility):
        control.setTranslatesAutoresizingMaskIntoConstraints_(False)
        field_row.addSubview_(control)
    NSLayoutConstraint.activateConstraints_(
        [
            field_row.widthAnchor().constraintEqualToConstant_(width),
            field_row.heightAnchor().constraintEqualToConstant_(24),
            secure.leadingAnchor().constraintEqualToAnchor_(
                field_row.leadingAnchor()
            ),
            secure.topAnchor().constraintEqualToAnchor_(field_row.topAnchor()),
            secure.bottomAnchor().constraintEqualToAnchor_(
                field_row.bottomAnchor()
            ),
            secure.trailingAnchor().constraintEqualToAnchor_constant_(
                visibility.leadingAnchor(),
                -6,
            ),
            revealed.leadingAnchor().constraintEqualToAnchor_(
                field_row.leadingAnchor()
            ),
            revealed.topAnchor().constraintEqualToAnchor_(
                field_row.topAnchor()
            ),
            revealed.bottomAnchor().constraintEqualToAnchor_(
                field_row.bottomAnchor()
            ),
            revealed.trailingAnchor().constraintEqualToAnchor_constant_(
                visibility.leadingAnchor(),
                -6,
            ),
            visibility.trailingAnchor().constraintEqualToAnchor_(
                field_row.trailingAnchor()
            ),
            visibility.centerYAnchor().constraintEqualToAnchor_(
                field_row.centerYAnchor()
            ),
            visibility.widthAnchor().constraintEqualToConstant_(24),
            visibility.heightAnchor().constraintEqualToConstant_(24),
        ]
    )

    status = NSTextField.labelWithString_("")
    status.setFont_(NSFont.systemFontOfSize_(11))
    status.setTextColor_(NSColor.secondaryLabelColor())
    status.setHidden_(True)
    stack = NSStackView.stackViewWithViews_([field_row, status])
    stack.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
    stack.setAlignment_(NSLayoutAttributeLeading)
    stack.setSpacing_(3)
    stack.setDetachesHiddenViews_(True)
    return stack, secure, revealed, visibility, status


class AlignedPopUpButton(NSPopUpButton):
    def alignmentRectInsets(self):
        insets = objc.super(AlignedPopUpButton, self).alignmentRectInsets()
        return NSEdgeInsets(
            insets.top,
            max(0.0, insets.left - 1.5),
            insets.bottom,
            max(0.0, insets.right - 1.5),
        )


def _popup(titles, *, width: int = CONTROL_WIDTH):
    popup = AlignedPopUpButton.alloc().initWithFrame_pullsDown_(
        NSMakeRect(0, 0, width, 26),
        False,
    )
    popup.addItemsWithTitles_(titles)
    popup.setFont_(NSFont.systemFontOfSize_(CONTROL_FONT_SIZE))
    popup.widthAnchor().constraintEqualToConstant_(width).setActive_(True)
    return popup


def _checkbox():
    return NSButton.checkboxWithTitle_target_action_("", None, None)


def _disclosure_image(expanded: bool, description: str):
    symbol = "chevron.down" if expanded else "chevron.right"
    image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(
        symbol,
        description,
    )
    image = image.imageWithSymbolConfiguration_(
        NSImageSymbolConfiguration.configurationWithPointSize_weight_(
            10,
            NSFontWeightSemibold,
        )
    )
    image.setTemplate_(True)
    return image


def _disclosure_button(
    target,
    identifier: str,
    *,
    title: str,
    description: str,
    tooltip: str,
):
    button = NSButton.buttonWithTitle_target_action_(
        title,
        target,
        "toggleAdvanced:",
    )
    button.setBordered_(False)
    button.setFont_(
        NSFont.systemFontOfSize_weight_(CONTROL_FONT_SIZE, NSFontWeightMedium)
    )
    button.setImage_(_disclosure_image(False, description))
    button.setImagePosition_(NSImageLeading)
    button.setIdentifier_(identifier)
    button.setToolTip_(tooltip)
    return button


def _is_dark_appearance(view) -> bool:
    appearance = view.effectiveAppearance()
    if appearance is None:
        return False
    best = appearance.bestMatchFromAppearancesWithNames_(
        ["NSAppearanceNameAqua", NSAppearanceNameDarkAqua]
    )
    return best == NSAppearanceNameDarkAqua


class SettingsRootView(NSView):
    def drawRect_(self, rect) -> None:
        NSColor.windowBackgroundColor().setFill()
        NSBezierPath.fillRect_(rect)


class SettingsCardView(NSView):
    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        dark = _is_dark_appearance(self)
        fill = (
            NSColor.colorWithCalibratedWhite_alpha_(1.0, 0.055)
            if dark
            else NSColor.colorWithCalibratedWhite_alpha_(1.0, 0.78)
        )
        stroke = (
            NSColor.colorWithCalibratedWhite_alpha_(1.0, 0.11)
            if dark
            else NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.09)
        )
        card = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(
                0.5,
                0.5,
                max(0.0, bounds.size.width - 1.0),
                max(0.0, bounds.size.height - 1.0),
            ),
            10.0,
            10.0,
        )
        fill.setFill()
        card.fill()
        stroke.setStroke()
        card.setLineWidth_(1.0)
        card.stroke()


def _card_container(inner_views, *, spacing: float = 10.0):
    box = SettingsCardView.alloc().initWithFrame_(
        NSMakeRect(0, 0, CARD_OUTER_WIDTH, 80)
    )
    box.setTranslatesAutoresizingMaskIntoConstraints_(False)

    stack = NSStackView.stackViewWithViews_(list(inner_views))
    stack.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
    stack.setAlignment_(NSLayoutAttributeLeading)
    stack.setSpacing_(spacing)
    stack.setDetachesHiddenViews_(True)
    stack.setTranslatesAutoresizingMaskIntoConstraints_(False)
    box.addSubview_(stack)
    for view in inner_views:
        if isinstance(view, (NSStackView, NSGridView, NSView)):
            view.widthAnchor().constraintLessThanOrEqualToAnchor_(
                stack.widthAnchor()
            ).setActive_(True)
    NSLayoutConstraint.activateConstraints_(
        [
            box.widthAnchor().constraintEqualToConstant_(CARD_OUTER_WIDTH),
            stack.leadingAnchor().constraintEqualToAnchor_constant_(
                box.leadingAnchor(),
                CARD_HORIZONTAL_PADDING + CARD_BORDER_WIDTH,
            ),
            stack.trailingAnchor().constraintEqualToAnchor_constant_(
                box.trailingAnchor(),
                -(CARD_HORIZONTAL_PADDING + CARD_BORDER_WIDTH),
            ),
            stack.topAnchor().constraintEqualToAnchor_constant_(
                box.topAnchor(),
                CARD_VERTICAL_PADDING + CARD_BORDER_WIDTH,
            ),
            stack.bottomAnchor().constraintEqualToAnchor_constant_(
                box.bottomAnchor(),
                -(CARD_VERTICAL_PADDING + CARD_BORDER_WIDTH),
            ),
        ]
    )
    return box


class SubtitlePreviewCardView(NSView):
    opacity = 0.82

    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        card = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(
                0.5,
                0.5,
                max(0.0, bounds.size.width - 1.0),
                max(0.0, bounds.size.height - 1.0),
            ),
            9.0,
            9.0,
        )
        NSColor.colorWithCalibratedRed_green_blue_alpha_(
            0.065,
            0.075,
            0.095,
            self.opacity,
        ).setFill()
        card.fill()
        NSColor.whiteColor().colorWithAlphaComponent_(0.16).setStroke()
        card.setLineWidth_(1.0)
        card.stroke()


def _apply_link_title(button, title: str) -> None:
    attrs = {
        NSFontAttributeName: NSFont.systemFontOfSize_weight_(
            11.5,
            NSFontWeightMedium,
        ),
        NSForegroundColorAttributeName: NSColor.linkColor(),
    }
    button.setAttributedTitle_(
        NSAttributedString.alloc().initWithString_attributes_(
            title,
            attrs,
        )
    )


def _link_button(target, action: str, title: str):
    button = NSButton.buttonWithTitle_target_action_(title, target, action)
    button.setBordered_(False)
    _apply_link_title(button, title)
    return button


class RoundedTextBoxView(NSView):
    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        dark = _is_dark_appearance(self)
        path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(
                1.0,
                0.5,
                max(0.0, bounds.size.width - 2.0),
                max(0.0, bounds.size.height - 1.0),
            ),
            5.5,
            5.5,
        )
        NSColor.textBackgroundColor().setFill()
        path.fill()
        stroke = (
            NSColor.colorWithCalibratedWhite_alpha_(1.0, 0.16)
            if dark
            else NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.16)
        )
        stroke.setStroke()
        path.setLineWidth_(1.0)
        path.stroke()


class PlaceholderTextView(NSTextView):
    placeholder_text = ""

    def setPlaceholderText_(self, text: str) -> None:
        self.placeholder_text = str(text or "")
        self.setNeedsDisplay_(True)

    def drawRect_(self, rect) -> None:
        objc.super(PlaceholderTextView, self).drawRect_(rect)
        if not str(self.string()) and self.placeholder_text:
            inset = self.textContainerInset()
            padding = (
                self.textContainer().lineFragmentPadding()
                if self.textContainer() is not None
                else 5.0
            )
            attrs = {
                NSFontAttributeName: self.font()
                or NSFont.systemFontOfSize_(CONTROL_FONT_SIZE),
                NSForegroundColorAttributeName: NSColor.placeholderTextColor(),
            }
            NSAttributedString.alloc().initWithString_attributes_(
                self.placeholder_text,
                attrs,
            ).drawInRect_(
                NSMakeRect(
                    inset.width + padding,
                    inset.height,
                    max(
                        0.0,
                        self.bounds().size.width - (inset.width + padding) * 2,
                    ),
                    max(0.0, self.bounds().size.height - inset.height * 2),
                )
            )


class FlippedSettingsDocumentView(NSView):
    def isFlipped(self):
        return True


class SettingsWindow(NSObject):
    @objc.python_method
    def configure(
        self,
        *,
        store,
        saved_callback,
        language_changed_callback=None,
    ):
        self.store = store
        self.saved_callback = saved_callback
        self.language_changed_callback = language_changed_callback
        self.interface_language = self.store.interface_language()
        self.localized_bindings = []
        self.localized_link_buttons = []
        self.loading = False
        self.display_preview_dirty = False
        self.asr_test_generation = 0
        self.translation_test_generation = 0
        self.active_translation_provider = "deepseek"
        self.translation_key_drafts = {}
        self.translation_key_originals = {}
        self.translation_key_exists = {}
        self.translation_key_dirty = {}
        self.translation_thinking_drafts = {}
        self.translation_base_url_drafts = {}
        self.translation_model_drafts = {}
        self.translation_custom_model_drafts = {}
        self.translation_extra_body_drafts = {}
        self.asr_custom_model_draft = ""
        self.asr_key_original = None
        self.asr_key_exists = False
        self.asr_key_dirty = False
        self.target_app_bundle_ids = [""]
        self.pane_contents = {}
        self.pane_scroll_views = {}
        self.tab_items = {}
        self.advanced_views = {}
        self.advanced_buttons = {}
        self.advanced_grids = {}
        self.transcription_advanced_rows = {}
        self.translation_dependent_controls = []

        style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, WINDOW_WIDTH, 580),
            style,
            NSBackingStoreBuffered,
            False,
        )
        self.window.setTitle_(self._t("pane.transcription.title"))
        self.window.setToolbarStyle_(NSWindowToolbarStylePreference)
        self.window.setReleasedWhenClosed_(False)
        self.window.setDelegate_(self)
        self.window.setBackgroundColor_(NSColor.windowBackgroundColor())
        self.window.setOpaque_(True)
        self.window.center()

        root = SettingsRootView.alloc().initWithFrame_(
            self.window.contentView().bounds()
        )
        self.window.setContentView_(root)

        self.tab_view = NSTabView.alloc().initWithFrame_(root.bounds())
        self.tab_view.setTabViewType_(NSNoTabsNoBorder)
        self.tab_view.setTranslatesAutoresizingMaskIntoConstraints_(False)
        root.addSubview_(self.tab_view)

        self._build_transcription_tab()
        self._build_translation_tab()
        self._build_display_tab()

        self.save_button = NSButton.buttonWithTitle_target_action_(
            self._t("common.save"),
            self,
            "saveSettings:",
        )
        self._bind_text(self.save_button, "setTitle_", "common.save")
        self.save_button.setKeyEquivalent_("\r")
        self.save_button.setTranslatesAutoresizingMaskIntoConstraints_(False)
        root.addSubview_(self.save_button)

        self.status_label = NSTextField.labelWithString_("")
        self.status_label.setFont_(NSFont.systemFontOfSize_(11.5))
        self.status_label.setTextColor_(NSColor.secondaryLabelColor())
        self.status_label.setTranslatesAutoresizingMaskIntoConstraints_(False)
        root.addSubview_(self.status_label)

        self.footer_separator = NSBox.alloc().initWithFrame_(
            NSMakeRect(0, 0, WINDOW_WIDTH, 1)
        )
        self.footer_separator.setBoxType_(NSBoxSeparator)
        self.footer_separator.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        root.addSubview_(self.footer_separator)

        NSLayoutConstraint.activateConstraints_(
            [
                self.tab_view.leadingAnchor().constraintEqualToAnchor_(
                    root.leadingAnchor()
                ),
                self.tab_view.trailingAnchor().constraintEqualToAnchor_(
                    root.trailingAnchor()
                ),
                self.tab_view.topAnchor().constraintEqualToAnchor_constant_(
                    root.topAnchor(),
                    TAB_TOP_INSET,
                ),
                self.tab_view.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.footer_separator.topAnchor(),
                    -TAB_FOOTER_GAP,
                ),
                self.footer_separator.leadingAnchor().constraintEqualToAnchor_(
                    root.leadingAnchor()
                ),
                self.footer_separator.trailingAnchor().constraintEqualToAnchor_(
                    root.trailingAnchor()
                ),
                self.footer_separator.bottomAnchor().constraintEqualToAnchor_constant_(
                    root.bottomAnchor(),
                    -FOOTER_HEIGHT,
                ),
                self.status_label.leadingAnchor().constraintEqualToAnchor_constant_(
                    root.leadingAnchor(),
                    CARD_SIDE_MARGIN,
                ),
                self.status_label.centerYAnchor().constraintEqualToAnchor_(
                    self.save_button.centerYAnchor()
                ),
                self.status_label.trailingAnchor().constraintLessThanOrEqualToAnchor_constant_(
                    self.save_button.leadingAnchor(),
                    -12,
                ),
                self.save_button.trailingAnchor().constraintEqualToAnchor_constant_(
                    root.trailingAnchor(),
                    -CARD_SIDE_MARGIN,
                ),
                self.save_button.bottomAnchor().constraintEqualToAnchor_constant_(
                    root.bottomAnchor(),
                    -13,
                ),
            ]
        )

        self.toolbar_items = {}
        self.toolbar = NSToolbar.alloc().initWithIdentifier_(
            "MacLiveSubtitleSettingsToolbar"
        )
        self.toolbar.setAllowsUserCustomization_(False)
        self.toolbar.setAutosavesConfiguration_(False)
        self.toolbar.setDisplayMode_(NSToolbarDisplayModeIconAndLabel)
        self.toolbar.setSizeMode_(NSToolbarSizeModeRegular)
        self.toolbar.setDelegate_(self)
        self.window.setToolbar_(self.toolbar)
        self.current_pane_identifier = next(iter(SETTINGS_PANES))
        self.toolbar.setSelectedItemIdentifier_(
            self.current_pane_identifier
        )
        return self

    @objc.python_method
    def _t(self, key: str) -> str:
        return settings_text(self.interface_language, key)

    @objc.python_method
    def _bind_text(self, control, setter: str, key: str):
        getattr(control, setter)(self._t(key))
        self.localized_bindings.append((control, setter, key))
        return control

    @objc.python_method
    def _localized_label(self, key: str):
        return self._bind_text(
            _label(self._t(key)),
            "setStringValue_",
            key,
        )

    @objc.python_method
    def _localized_form_label(self, key: str):
        return self._bind_text(
            _form_label(self._t(key)),
            "setStringValue_",
            key,
        )

    @objc.python_method
    def _localized_section_title(self, key: str):
        return self._bind_text(
            _section_title(self._t(key)),
            "setStringValue_",
            key,
        )

    @objc.python_method
    def _localized_body(self, key: str):
        return self._bind_text(
            _body_label(self._t(key)),
            "setStringValue_",
            key,
        )

    @objc.python_method
    def _localized_field_group(
        self,
        title_key: str,
        control,
        helper_key: str | None = None,
    ):
        views = [self._localized_label(title_key), control]
        if helper_key is not None:
            views.append(self._localized_body(helper_key))
        group = NSStackView.stackViewWithViews_(views)
        group.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        group.setAlignment_(NSLayoutAttributeLeading)
        group.setSpacing_(5)
        group.widthAnchor().constraintEqualToConstant_(
            PANE_CONTENT_WIDTH
        ).setActive_(True)
        return group

    @objc.python_method
    def _localized_section_card(self, title_key: str, views):
        return _card_container(
            [self._localized_section_title(title_key), *views],
            spacing=11.0,
        )

    @objc.python_method
    def _bind_tooltip(self, control, key: str) -> None:
        self._bind_text(control, "setToolTip_", key)

    @objc.python_method
    def _provider_popup_titles(self):
        return [
            self._t(PROVIDER_TITLE_KEYS[title]) for title in PROVIDER_ORDER
        ]

    @objc.python_method
    def _thinking_popup_titles(self):
        return [
            self._t(THINKING_TITLE_KEYS[value]) for value in THINKING_OPTIONS
        ]

    @objc.python_method
    def _funasr_region_titles(self):
        return [
            self._t(FUNASR_REGION_TITLE_KEYS[region])
            for region in FUNASR_REGION_ORDER
        ]

    @objc.python_method
    def _asr_preset_titles(self):
        return [
            self._t(ASR_PRESET_TITLE_KEYS[model])
            for model in ASR_PRESET_ORDER
        ]

    @objc.python_method
    def _vad_model_titles(self):
        return [
            self._t(VAD_MODEL_TITLE_KEYS[model]) for model in VAD_MODEL_ORDER
        ]

    @objc.python_method
    def _audio_capture_titles(self):
        return [
            self._t(AUDIO_CAPTURE_TITLE_KEYS[backend])
            for backend in AUDIO_CAPTURE_BACKENDS
        ]

    @objc.python_method
    def _display_mode_titles(self):
        return [
            self._t(DISPLAY_MODE_TITLE_KEYS[mode]) for mode in DISPLAY_MODES
        ]

    @objc.python_method
    def _replace_popup_titles(self, popup, titles) -> None:
        selected_index = max(0, popup.indexOfSelectedItem())
        popup.removeAllItems()
        popup.addItemsWithTitles_(titles)
        popup.selectItemAtIndex_(min(selected_index, len(titles) - 1))

    @objc.python_method
    def _selected_provider_title(self) -> str:
        return PROVIDER_ORDER[self.translation_provider.indexOfSelectedItem()]

    @objc.python_method
    def _selected_asr_preset(self) -> str:
        return ASR_PRESET_ORDER[self.asr_model_preset.indexOfSelectedItem()]

    @objc.python_method
    def _translation_model_presets(
        self,
        provider_title: str | None = None,
    ) -> tuple[str, ...]:
        title = provider_title or self._selected_provider_title()
        return TRANSLATION_PROVIDERS[title]["models"]

    @objc.python_method
    def _translation_model_preset_titles(
        self,
        provider_title: str | None = None,
    ) -> list[str]:
        return [
            self._t(f"translation.model_preset.{model_id}")
            for model_id in self._translation_model_presets(provider_title)
        ]

    @objc.python_method
    def _selected_translation_model_preset(self) -> str:
        models = self._translation_model_presets()
        if not models:
            return "custom"
        index = self.translation_model_preset.indexOfSelectedItem()
        if 0 <= index < len(models):
            return models[index]
        return models[0]

    @objc.python_method
    def _refresh_asr_model_help(self) -> None:
        preset = self._selected_asr_preset()
        self.asr_model_help_label.setStringValue_(
            self._t(f"asr_preset_help.{preset}")
        )

    @objc.python_method
    def _refresh_translation_model_help(self) -> None:
        provider_title = self._selected_provider_title()
        if provider_title == "Custom":
            key = "translation.model_preset_help.custom_provider"
        else:
            preset = self._selected_translation_model_preset()
            key = f"translation.model_preset_help.{preset}"
        self.translation_model_help_label.setStringValue_(self._t(key))

    @objc.python_method
    def _populate_translation_model_presets(
        self,
        provider_title: str,
        model: str,
        *,
        show_base_url: bool = False,
    ) -> None:
        models = self._translation_model_presets(provider_title)
        was_base_hidden = self.translation_base_url_group.isHidden()
        was_preset_hidden = self.translation_model_preset.isHidden()
        was_model_hidden = self.translation_model.isHidden()

        is_custom_provider = provider_title == "Custom"
        self.translation_base_url_group.setHidden_(
            not (is_custom_provider or show_base_url)
        )

        if is_custom_provider:
            self.translation_model_preset.setHidden_(True)
            self.translation_model.setHidden_(False)
        else:
            self.translation_model_preset.removeAllItems()
            self.translation_model_preset.addItemsWithTitles_(
                self._translation_model_preset_titles(provider_title)
            )
            self.translation_model_preset.setHidden_(False)
            normalized = (model or "").strip()
            if normalized in models and normalized != "custom":
                self.translation_model_preset.selectItemAtIndex_(
                    models.index(normalized)
                )
                self.translation_model.setHidden_(True)
            else:
                self.translation_model_preset.selectItemAtIndex_(
                    models.index("custom")
                )
                self.translation_custom_model_drafts[
                    TRANSLATION_PROVIDERS[provider_title]["id"]
                ] = normalized
                self.translation_model.setHidden_(False)

        self._refresh_translation_model_help()
        visibility_changed = (
            was_base_hidden != self.translation_base_url_group.isHidden()
            or was_preset_hidden != self.translation_model_preset.isHidden()
            or was_model_hidden != self.translation_model.isHidden()
        )
        if (
            visibility_changed
            and not self.loading
            and self.current_pane_identifier == "settings.translation"
        ):
            self.pane_contents["settings.translation"].layoutSubtreeIfNeeded()
            self._resize_for_pane(
                self._height_for_pane("settings.translation"),
                animate=self.window.isVisible(),
            )

    @objc.python_method
    def _set_credential_status_text(self, label, text: str) -> None:
        label.setStringValue_(text)
        label.setHidden_(not bool(text))

    @objc.python_method
    def _populate_target_apps(self, selected_bundle_id: str = "") -> None:
        running = list_capturable_applications()
        name_counts: dict[str, int] = {}
        for _bundle_id, name in running:
            name_counts[name] = name_counts.get(name, 0) + 1

        entries = [("", self._t("transcription.target_app_all"))]
        seen_bundles = {""}
        for bundle_id, name in running:
            if bundle_id in seen_bundles:
                continue
            seen_bundles.add(bundle_id)
            label = (
                f"{name} ({bundle_id})"
                if name_counts.get(name, 0) > 1
                else name
            )
            entries.append((bundle_id, label))
        if selected_bundle_id and selected_bundle_id not in seen_bundles:
            entries.append((selected_bundle_id, selected_bundle_id))

        self.target_app_bundle_ids = [bundle_id for bundle_id, _ in entries]
        self.target_app_popup.removeAllItems()
        menu = self.target_app_popup.menu()
        selected_index = 0
        for index, (bundle_id, label) in enumerate(entries):
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                label,
                None,
                "",
            )
            item.setRepresentedObject_(bundle_id)
            menu.addItem_(item)
            if bundle_id == selected_bundle_id:
                selected_index = index
        self.target_app_popup.selectItemAtIndex_(selected_index)

    @objc.python_method
    def _apply_language(self) -> None:
        for control, setter, key in self.localized_bindings:
            getattr(control, setter)(self._t(key))
        for button, key in self.localized_link_buttons:
            _apply_link_title(button, self._t(key))

        self._replace_popup_titles(
            self.translation_provider,
            self._provider_popup_titles(),
        )
        provider_title = self._selected_provider_title()
        if provider_title != "Custom":
            self._replace_popup_titles(
                self.translation_model_preset,
                self._translation_model_preset_titles(provider_title),
            )
        self._replace_popup_titles(
            self.translation_thinking,
            self._thinking_popup_titles(),
        )
        self._replace_popup_titles(
            self.asr_region,
            self._funasr_region_titles(),
        )
        self._replace_popup_titles(
            self.asr_model_preset,
            self._asr_preset_titles(),
        )
        self._refresh_asr_model_help()
        self._refresh_translation_model_help()
        self._replace_popup_titles(
            self.vad_model_popup,
            self._vad_model_titles(),
        )
        self._replace_popup_titles(
            self.audio_capture_backend,
            self._audio_capture_titles(),
        )
        self._replace_popup_titles(
            self.display_mode_popup,
            self._display_mode_titles(),
        )
        current_bundle = self._selected_target_app_bundle_id()
        self._populate_target_apps(current_bundle)
        self.interface_language_popup.selectItemAtIndex_(
            INTERFACE_LANGUAGES.index(self.interface_language)
        )

        for identifier, pane in SETTINGS_PANES.items():
            title = self._t(pane["title_key"])
            description = self._t(pane["description_key"])
            item = self.toolbar_items[identifier]
            item.setLabel_(title)
            item.setPaletteLabel_(title)
            item.setToolTip_(description)
            self.tab_items[identifier].setLabel_(title)

        for identifier, button in self.advanced_buttons.items():
            expanded = not self.advanced_views[identifier].isHidden()
            button.setTitle_(self._t("common.advanced"))
            button.setImage_(
                _disclosure_image(
                    expanded,
                    self._t("common.advanced_description"),
                )
            )
            button.setToolTip_(
                self._t(
                    "common.hide_advanced"
                    if expanded
                    else "common.show_advanced"
                )
            )

        self._set_visibility_button(
            self.asr_key_visibility,
            revealed=not self.asr_key_revealed.isHidden(),
        )
        self._set_visibility_button(
            self.translation_key_visibility,
            revealed=not self.translation_key_revealed.isHidden(),
        )
        self._set_credential_status_text(
            self.asr_key_status,
            self._credential_status(
                self.asr_key_exists,
                self._current_credential_value(
                    self.asr_key,
                    self.asr_key_revealed,
                ),
                self.asr_key_original,
                self.asr_key_dirty,
            ),
        )
        provider = self.active_translation_provider
        self._set_credential_status_text(
            self.translation_key_status,
            self._credential_status(
                self.translation_key_exists[provider],
                self._current_credential_value(
                    self.translation_key,
                    self.translation_key_revealed,
                ),
                self.translation_key_originals[provider],
                self.translation_key_dirty[provider],
            ),
        )
        self.asr_test_result.setStringValue_("")
        self.translation_test_result.setStringValue_("")
        self._set_status("", error=False)
        self._update_display_preview_card()
        self.window.setTitle_(
            self._t(SETTINGS_PANES[self.current_pane_identifier]["title_key"])
        )
        self.pane_contents[
            self.current_pane_identifier
        ].layoutSubtreeIfNeeded()
        self._resize_for_pane(
            self._height_for_pane(self.current_pane_identifier),
            animate=self.window.isVisible(),
        )
        self.window.makeFirstResponder_(None)

    def toolbarAllowedItemIdentifiers_(self, _toolbar):
        return [
            NSToolbarFlexibleSpaceItemIdentifier,
            *SETTINGS_PANES,
        ]

    def toolbarDefaultItemIdentifiers_(self, _toolbar):
        return [
            NSToolbarFlexibleSpaceItemIdentifier,
            *SETTINGS_PANES,
            NSToolbarFlexibleSpaceItemIdentifier,
        ]

    def toolbarSelectableItemIdentifiers_(self, _toolbar):
        return list(SETTINGS_PANES)

    def toolbar_itemForItemIdentifier_willBeInsertedIntoToolbar_(
        self,
        _toolbar,
        identifier,
        _will_insert,
    ):
        pane_identifier = str(identifier)
        pane = SETTINGS_PANES[pane_identifier]
        item = NSToolbarItem.alloc().initWithItemIdentifier_(identifier)
        title = self._t(pane["title_key"])
        item.setLabel_(title)
        item.setPaletteLabel_(title)
        item.setToolTip_(self._t(pane["description_key"]))
        image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(
            pane["symbol"],
            title,
        )
        image = image.imageWithSymbolConfiguration_(
            NSImageSymbolConfiguration.configurationWithPointSize_weight_(
                18,
                NSFontWeightSemibold,
            )
        )
        image.setTemplate_(True)
        item.setImage_(image)
        item.setTarget_(self)
        item.setAction_("selectSettingsPane:")
        self.toolbar_items[pane_identifier] = item
        return item

    def selectSettingsPane_(self, sender) -> None:
        self._select_pane(
            str(sender.itemIdentifier()),
            animate=self.window.isVisible(),
        )

    @objc.python_method
    def _select_pane(
        self,
        identifier: str,
        *,
        animate: bool,
    ) -> None:
        pane = SETTINGS_PANES[identifier]
        self.current_pane_identifier = identifier
        self.tab_view.selectTabViewItemAtIndex_(pane["index"])
        self.toolbar.setSelectedItemIdentifier_(identifier)
        self.window.setTitle_(self._t(pane["title_key"]))
        self._resize_for_pane(
            self._height_for_pane(identifier),
            animate=animate,
        )
        self.window.makeFirstResponder_(None)

    @objc.python_method
    def _height_for_pane(self, identifier: str) -> float:
        content = self.pane_contents[identifier]
        content.layoutSubtreeIfNeeded()
        content_height = content.fittingSize().height
        surrounding_height = (
            TAB_TOP_INSET
            + TAB_FOOTER_GAP
            + FOOTER_HEIGHT
            + (PANE_CONTENT_INSET * 2)
        )
        desired = max(MIN_SETTINGS_HEIGHT, content_height + surrounding_height)
        screen = self.window.screen() or NSScreen.mainScreen()
        if screen is not None:
            max_content_height = max(
                MIN_SETTINGS_HEIGHT,
                screen.visibleFrame().size.height - 110.0,
            )
            desired = min(desired, max_content_height)
        return desired

    @objc.python_method
    def _resize_for_pane(
        self,
        target_height: float,
        *,
        animate: bool,
    ) -> None:
        current_height = self.window.contentView().frame().size.height
        delta = target_height - current_height
        if abs(delta) < 1:
            return
        frame = self.window.frame()
        resized = NSMakeRect(
            frame.origin.x,
            frame.origin.y - delta,
            frame.size.width,
            frame.size.height + delta,
        )
        screen = self.window.screen() or NSScreen.mainScreen()
        if screen is not None:
            visible = screen.visibleFrame()
            min_y = visible.origin.y
            max_top = visible.origin.y + visible.size.height
            if resized.origin.y < min_y:
                resized.origin.y = min_y
            if resized.origin.y + resized.size.height > max_top:
                resized.origin.y = max(min_y, max_top - resized.size.height)
        self.window.setFrame_display_animate_(resized, True, animate)

    @objc.python_method
    def _build_grid(self, rows):
        grid = NSGridView.gridViewWithViews_(
            [
                [self._localized_form_label(label_key), control]
                for label_key, control in rows
            ]
        )
        grid.setRowSpacing_(10)
        grid.setColumnSpacing_(FORM_COLUMN_SPACING)
        grid.setYPlacement_(NSGridCellPlacementCenter)
        grid.columnAtIndex_(0).setWidth_(FORM_LABEL_WIDTH)
        grid.columnAtIndex_(1).setWidth_(CONTROL_WIDTH)
        return grid

    @objc.python_method
    def _build_transcription_tab(self) -> None:
        self.asr_model = _text_field("", width=PANE_CONTENT_WIDTH)
        self.asr_model.setDelegate_(self)
        self._bind_text(
            self.asr_model,
            "setPlaceholderString_",
            "transcription.custom_model_placeholder",
        )
        self._bind_tooltip(self.asr_model, "transcription.model_help")

        self.asr_model_preset = _popup(
            self._asr_preset_titles(),
            width=PANE_CONTENT_WIDTH,
        )
        self.asr_model_preset.setTarget_(self)
        self.asr_model_preset.setAction_("asrPresetChanged:")
        self._bind_tooltip(
            self.asr_model_preset,
            "transcription.model_preset_help",
        )
        self.asr_model_help_label = _body_label("")

        self.audio_capture_backend = _popup(self._audio_capture_titles())
        self.audio_capture_backend.setTarget_(self)
        self.audio_capture_backend.setAction_("audioCaptureBackendChanged:")
        self._bind_tooltip(
            self.audio_capture_backend,
            "transcription.audio_capture_help",
        )

        self.target_app_popup = _popup(
            [self._t("transcription.target_app_all")],
            width=PANE_CONTENT_WIDTH - 78,
        )
        self._bind_tooltip(
            self.target_app_popup,
            "transcription.target_app_help",
        )
        self.refresh_apps_button = NSButton.buttonWithTitle_target_action_(
            self._t("common.refresh"),
            self,
            "refreshTargetApps:",
        )
        self._bind_text(self.refresh_apps_button, "setTitle_", "common.refresh")
        self.refresh_apps_button.setFont_(
            NSFont.systemFontOfSize_(CONTROL_FONT_SIZE - 1)
        )
        self.refresh_apps_button.widthAnchor().constraintEqualToConstant_(
            70
        ).setActive_(True)
        target_app_row = NSStackView.stackViewWithViews_(
            [self.target_app_popup, self.refresh_apps_button]
        )
        target_app_row.setOrientation_(
            NSUserInterfaceLayoutOrientationHorizontal
        )
        target_app_row.setSpacing_(8)

        self.asr_region = _popup(
            self._funasr_region_titles(),
            width=PANE_CONTENT_WIDTH,
        )
        self.asr_region.setTarget_(self)
        self.asr_region.setAction_("asrRegionChanged:")
        self._bind_tooltip(self.asr_region, "transcription.region_help")

        (
            self.asr_key_control,
            self.asr_key,
            self.asr_key_revealed,
            self.asr_key_visibility,
            self.asr_key_status,
        ) = _credential_control(
            self,
            "toggleASRKeyVisibility:",
            width=PANE_CONTENT_WIDTH,
        )
        self.source_language = _text_field(
            "auto, zh, en, ja",
            width=PANE_CONTENT_WIDTH,
        )
        self._bind_tooltip(
            self.source_language,
            "transcription.source_language_help",
        )
        self.asr_proxy_url = _text_field(
            "http://127.0.0.1:7890",
            width=PANE_CONTENT_WIDTH,
        )
        self.asr_proxy_url.setDelegate_(self)
        self._bind_tooltip(self.asr_proxy_url, "transcription.proxy_tooltip")

        self.asr_workspace_id = _text_field("ws-xxxxxxxx")
        self.asr_workspace_id.setDelegate_(self)
        self._bind_tooltip(
            self.asr_workspace_id,
            "transcription.workspace_id_help",
        )
        self.vad_model_popup = _popup(self._vad_model_titles())
        self._bind_tooltip(
            self.vad_model_popup,
            "transcription.vad_model_help",
        )
        self.vocabulary_id_field = _text_field("vocab-xxxxxxxx")
        self._bind_tooltip(
            self.vocabulary_id_field,
            "transcription.vocabulary_id_help",
        )

        self.semantic_punctuation = _checkbox()
        self.semantic_punctuation.setTarget_(self)
        self.semantic_punctuation.setAction_("semanticPunctuationChanged:")
        self._bind_text(
            self.semantic_punctuation,
            "setTitle_",
            "transcription.semantic_punctuation",
        )
        self._bind_tooltip(
            self.semantic_punctuation,
            "transcription.semantic_punctuation_help",
        )
        self.max_silence = _text_field("0 or 200-6000")
        self._bind_tooltip(
            self.max_silence,
            "transcription.maximum_silence_help",
        )
        self.multi_threshold = _checkbox()
        self._bind_tooltip(
            self.multi_threshold,
            "transcription.multi_threshold_help",
        )

        self.asr_test_button = NSButton.buttonWithTitle_target_action_(
            self._t("common.test_connection"),
            self,
            "testASR:",
        )
        self._bind_text(
            self.asr_test_button,
            "setTitle_",
            "common.test_connection",
        )
        self.asr_test_result = _label("")
        test_row = NSStackView.stackViewWithViews_(
            [self.asr_test_button, self.asr_test_result]
        )
        test_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        test_row.setDistribution_(NSStackViewDistributionFill)
        test_row.setSpacing_(10)

        self.asr_china_guide_button = _link_button(
            self,
            "openChinaAPIKeyGuide:",
            self._t("transcription.china_guide"),
        )
        self.localized_link_buttons.append(
            (self.asr_china_guide_button, "transcription.china_guide")
        )
        self._bind_tooltip(
            self.asr_china_guide_button,
            "transcription.china_guide_help",
        )
        self.asr_international_guide_button = _link_button(
            self,
            "openInternationalAPIKeyGuide:",
            self._t("transcription.international_guide"),
        )
        self.localized_link_buttons.append(
            (
                self.asr_international_guide_button,
                "transcription.international_guide",
            )
        )
        self._bind_tooltip(
            self.asr_international_guide_button,
            "transcription.international_guide_help",
        )
        guide_sep = NSTextField.labelWithString_("·")
        guide_sep.setFont_(NSFont.systemFontOfSize_(11.5))
        guide_sep.setTextColor_(NSColor.tertiaryLabelColor())
        guide_links = NSStackView.stackViewWithViews_(
            [
                self.asr_china_guide_button,
                guide_sep,
                self.asr_international_guide_button,
            ]
        )
        guide_links.setOrientation_(
            NSUserInterfaceLayoutOrientationHorizontal
        )
        guide_links.setSpacing_(6)

        api_key_header = NSView.alloc().initWithFrame_(
            NSMakeRect(0, 0, PANE_CONTENT_WIDTH, 18)
        )
        api_key_label = self._localized_label("common.api_key")
        api_key_label.setTranslatesAutoresizingMaskIntoConstraints_(False)
        guide_links.setTranslatesAutoresizingMaskIntoConstraints_(False)
        api_key_header.addSubview_(api_key_label)
        api_key_header.addSubview_(guide_links)
        NSLayoutConstraint.activateConstraints_(
            [
                api_key_header.widthAnchor().constraintEqualToConstant_(
                    PANE_CONTENT_WIDTH
                ),
                api_key_header.heightAnchor().constraintEqualToConstant_(18),
                api_key_label.leadingAnchor().constraintEqualToAnchor_(
                    api_key_header.leadingAnchor()
                ),
                api_key_label.centerYAnchor().constraintEqualToAnchor_(
                    api_key_header.centerYAnchor()
                ),
                guide_links.trailingAnchor().constraintEqualToAnchor_(
                    api_key_header.trailingAnchor()
                ),
                guide_links.centerYAnchor().constraintEqualToAnchor_(
                    api_key_header.centerYAnchor()
                ),
                api_key_label.trailingAnchor().constraintLessThanOrEqualToAnchor_constant_(
                    guide_links.leadingAnchor(),
                    -10,
                ),
            ]
        )
        api_key_group = NSStackView.stackViewWithViews_(
            [
                api_key_header,
                self.asr_key_control,
                self._localized_body("transcription.api_key_help"),
            ]
        )
        api_key_group.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        api_key_group.setAlignment_(NSLayoutAttributeLeading)
        api_key_group.setSpacing_(5)
        api_key_group.widthAnchor().constraintEqualToConstant_(
            PANE_CONTENT_WIDTH
        ).setActive_(True)

        asr_model_group = NSStackView.stackViewWithViews_(
            [
                self._localized_label("transcription.model_preset"),
                self.asr_model_preset,
                self.asr_model,
                self.asr_model_help_label,
            ]
        )
        asr_model_group.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        asr_model_group.setAlignment_(NSLayoutAttributeLeading)
        asr_model_group.setSpacing_(5)
        asr_model_group.setDetachesHiddenViews_(True)
        asr_model_group.widthAnchor().constraintEqualToConstant_(
            PANE_CONTENT_WIDTH
        ).setActive_(True)

        api_card = self._localized_section_card(
            "common.api_access",
            [
                self._localized_field_group(
                    "transcription.region",
                    self.asr_region,
                    "transcription.region_help",
                ),
                asr_model_group,
                api_key_group,
                self._localized_field_group(
                    "common.proxy",
                    self.asr_proxy_url,
                    "transcription.proxy_help",
                ),
                test_row,
            ],
        )
        language_card = self._localized_section_card(
            "transcription.language_section",
            [
                self._localized_field_group(
                    "transcription.target_app",
                    target_app_row,
                    "transcription.target_app_help",
                ),
                self._localized_field_group(
                    "transcription.source_language",
                    self.source_language,
                    "transcription.source_language_help",
                ),
                self.semantic_punctuation,
            ],
        )

        advanced_rows = [
            ("transcription.audio_capture", self.audio_capture_backend),
            ("transcription.workspace_id", self.asr_workspace_id),
            ("transcription.vad_model", self.vad_model_popup),
            ("transcription.vocabulary_id", self.vocabulary_id_field),
            ("transcription.maximum_silence", self.max_silence),
            ("transcription.multi_threshold", self.multi_threshold),
        ]
        self._add_tab(
            "settings.transcription",
            [],
            leading_views=[api_card, language_card],
            advanced_rows=advanced_rows,
        )
        adv_grid = self.advanced_grids["settings.transcription"]
        self.transcription_advanced_rows = {
            label_key: adv_grid.rowAtIndex_(idx)
            for idx, (label_key, _control) in enumerate(advanced_rows)
        }

    @objc.python_method
    def _build_translation_tab(self) -> None:
        self.translation_enabled = NSSwitch.alloc().initWithFrame_(
            NSMakeRect(0, 0, 42, 25)
        )
        self.translation_enabled.setTarget_(self)
        self.translation_enabled.setAction_("translationEnabledChanged:")
        self._bind_tooltip(
            self.translation_enabled,
            "translation.enable_help",
        )
        self.translation_provider = _popup(
            self._provider_popup_titles(),
            width=PANE_CONTENT_WIDTH,
        )
        self.translation_provider.setTarget_(self)
        self.translation_provider.setAction_("translationProviderChanged:")
        self.translation_base_url = _text_field(
            "https://api.openai.com/v1",
            width=PANE_CONTENT_WIDTH,
        )
        self.translation_base_url.setDelegate_(self)
        self._bind_tooltip(
            self.translation_base_url,
            "translation.base_url_help",
        )
        self.translation_proxy_url = _text_field(
            "http://127.0.0.1:7890",
            width=PANE_CONTENT_WIDTH,
        )
        self.translation_proxy_url.setDelegate_(self)
        self._bind_tooltip(
            self.translation_proxy_url,
            "translation.proxy_tooltip",
        )
        self.translation_model_preset = _popup(
            self._translation_model_preset_titles("DeepSeek"),
            width=PANE_CONTENT_WIDTH,
        )
        self.translation_model_preset.setTarget_(self)
        self.translation_model_preset.setAction_(
            "translationModelPresetChanged:"
        )
        self._bind_tooltip(
            self.translation_model_preset,
            "translation.model_help",
        )
        self.translation_model = _text_field("", width=PANE_CONTENT_WIDTH)
        self.translation_model.setDelegate_(self)
        self._bind_text(
            self.translation_model,
            "setPlaceholderString_",
            "translation.custom_model_placeholder",
        )
        self._bind_tooltip(self.translation_model, "translation.model_help")
        self.translation_model_help_label = _body_label("")
        self.translation_thinking = _popup(self._thinking_popup_titles())
        self._bind_tooltip(
            self.translation_thinking,
            "translation.thinking_help",
        )
        (
            self.translation_key_control,
            self.translation_key,
            self.translation_key_revealed,
            self.translation_key_visibility,
            self.translation_key_status,
        ) = _credential_control(
            self,
            "toggleTranslationKeyVisibility:",
            width=PANE_CONTENT_WIDTH,
        )
        self.target_language = _text_field(
            "Simplified Chinese",
            width=PANE_CONTENT_WIDTH,
        )
        self.temperature = _text_field("1.0")
        self._bind_tooltip(self.temperature, "translation.temperature_help")
        self.translation_custom_prompt_box = RoundedTextBoxView.alloc().initWithFrame_(
            NSMakeRect(0, 0, CONTROL_WIDTH, 68)
        )
        self.translation_custom_prompt_box.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        self.translation_custom_prompt_scroll = NSScrollView.alloc().initWithFrame_(
            NSMakeRect(1, 1, CONTROL_WIDTH - 2, 66)
        )
        self.translation_custom_prompt_scroll.setBorderType_(NSNoBorder)
        self.translation_custom_prompt_scroll.setDrawsBackground_(False)
        self.translation_custom_prompt_scroll.setHasVerticalScroller_(True)
        self.translation_custom_prompt_scroll.setHasHorizontalScroller_(False)
        self.translation_custom_prompt_scroll.setAutohidesScrollers_(True)
        self.translation_custom_prompt_scroll.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        self.translation_custom_prompt = PlaceholderTextView.alloc().initWithFrame_(
            NSMakeRect(0, 0, CONTROL_WIDTH - 4, 62)
        )
        self.translation_custom_prompt.setMinSize_(NSMakeSize(0.0, 62.0))
        self.translation_custom_prompt.setMaxSize_(NSMakeSize(1e7, 1e7))
        self.translation_custom_prompt.setVerticallyResizable_(True)
        self.translation_custom_prompt.setHorizontallyResizable_(False)
        self.translation_custom_prompt.setAutoresizingMask_(NSViewWidthSizable)
        self.translation_custom_prompt.setRichText_(False)
        self.translation_custom_prompt.setAllowsUndo_(True)
        self.translation_custom_prompt.setAutomaticQuoteSubstitutionEnabled_(
            False
        )
        self.translation_custom_prompt.setAutomaticDashSubstitutionEnabled_(
            False
        )
        self.translation_custom_prompt.setFont_(
            NSFont.systemFontOfSize_(CONTROL_FONT_SIZE)
        )
        self.translation_custom_prompt.setDrawsBackground_(False)
        self.translation_custom_prompt.setTextColor_(NSColor.labelColor())
        self.translation_custom_prompt.setInsertionPointColor_(
            NSColor.labelColor()
        )
        self.translation_custom_prompt.setTextContainerInset_(NSMakeSize(4, 4))
        if self.translation_custom_prompt.textContainer() is not None:
            self.translation_custom_prompt.textContainer().setContainerSize_(
                NSMakeSize(CONTROL_WIDTH - 14, 1e7)
            )
            self.translation_custom_prompt.textContainer().setWidthTracksTextView_(
                True
            )
        self.translation_custom_prompt_scroll.setDocumentView_(
            self.translation_custom_prompt
        )
        self.translation_custom_prompt_box.addSubview_(
            self.translation_custom_prompt_scroll
        )
        NSLayoutConstraint.activateConstraints_(
            [
                self.translation_custom_prompt_box.widthAnchor().constraintEqualToConstant_(
                    CONTROL_WIDTH
                ),
                self.translation_custom_prompt_box.heightAnchor().constraintEqualToConstant_(
                    68
                ),
                self.translation_custom_prompt_scroll.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.translation_custom_prompt_box.leadingAnchor(),
                    2,
                ),
                self.translation_custom_prompt_scroll.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.translation_custom_prompt_box.trailingAnchor(),
                    -2,
                ),
                self.translation_custom_prompt_scroll.topAnchor().constraintEqualToAnchor_constant_(
                    self.translation_custom_prompt_box.topAnchor(),
                    2,
                ),
                self.translation_custom_prompt_scroll.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.translation_custom_prompt_box.bottomAnchor(),
                    -2,
                ),
            ]
        )
        self._bind_text(
            self.translation_custom_prompt,
            "setPlaceholderText_",
            "translation.custom_prompt_placeholder",
        )
        self._bind_tooltip(
            self.translation_custom_prompt,
            "translation.custom_prompt_help",
        )
        self._bind_tooltip(
            self.translation_custom_prompt_box,
            "translation.custom_prompt_help",
        )

        self.translation_test_button = NSButton.buttonWithTitle_target_action_(
            self._t("common.test_connection"),
            self,
            "testTranslation:",
        )
        self._bind_text(
            self.translation_test_button,
            "setTitle_",
            "common.test_connection",
        )
        self.translation_test_result = _label("")
        test_row = NSStackView.stackViewWithViews_(
            [self.translation_test_button, self.translation_test_result]
        )
        test_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        test_row.setDistribution_(NSStackViewDistributionFill)
        test_row.setSpacing_(10)

        enabled_row = NSStackView.stackViewWithViews_(
            [
                self._localized_label("translation.enable"),
                self.translation_enabled,
            ]
        )
        enabled_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        enabled_row.setSpacing_(8)

        service_header = NSView.alloc().initWithFrame_(
            NSMakeRect(0, 0, PANE_CONTENT_WIDTH, 26)
        )
        service_title = self._localized_section_title("translation.service")
        service_title.setTranslatesAutoresizingMaskIntoConstraints_(False)
        enabled_row.setTranslatesAutoresizingMaskIntoConstraints_(False)
        service_header.addSubview_(service_title)
        service_header.addSubview_(enabled_row)
        NSLayoutConstraint.activateConstraints_(
            [
                service_header.widthAnchor().constraintEqualToConstant_(
                    PANE_CONTENT_WIDTH
                ),
                service_header.heightAnchor().constraintEqualToConstant_(26),
                service_title.leadingAnchor().constraintEqualToAnchor_(
                    service_header.leadingAnchor()
                ),
                service_title.centerYAnchor().constraintEqualToAnchor_(
                    service_header.centerYAnchor()
                ),
                enabled_row.trailingAnchor().constraintEqualToAnchor_(
                    service_header.trailingAnchor()
                ),
                enabled_row.centerYAnchor().constraintEqualToAnchor_(
                    service_header.centerYAnchor()
                ),
                service_title.trailingAnchor().constraintLessThanOrEqualToAnchor_constant_(
                    enabled_row.leadingAnchor(),
                    -12,
                ),
            ]
        )

        self.translation_base_url_group = self._localized_field_group(
            "translation.base_url",
            self.translation_base_url,
            "translation.base_url_help",
        )
        translation_model_group = NSStackView.stackViewWithViews_(
            [
                self._localized_label("translation.model"),
                self.translation_model_preset,
                self.translation_model,
                self.translation_model_help_label,
            ]
        )
        translation_model_group.setOrientation_(
            NSUserInterfaceLayoutOrientationVertical
        )
        translation_model_group.setAlignment_(NSLayoutAttributeLeading)
        translation_model_group.setSpacing_(5)
        translation_model_group.setDetachesHiddenViews_(True)
        translation_model_group.widthAnchor().constraintEqualToConstant_(
            PANE_CONTENT_WIDTH
        ).setActive_(True)

        service_card = _card_container(
            [
                service_header,
                self._localized_field_group(
                    "translation.provider",
                    self.translation_provider,
                ),
                self.translation_base_url_group,
                translation_model_group,
                self._localized_field_group(
                    "translation.target_language",
                    self.target_language,
                    "translation.target_language_help",
                ),
            ],
            spacing=11.0,
        )
        api_card = self._localized_section_card(
            "common.api_access",
            [
                self._localized_field_group(
                    "common.api_key",
                    self.translation_key_control,
                    "translation.api_key_help",
                ),
                self._localized_field_group(
                    "common.proxy",
                    self.translation_proxy_url,
                    "translation.proxy_help",
                ),
                test_row,
            ],
        )

        self.translation_dependent_controls = [
            self.translation_provider,
            self.translation_base_url,
            self.translation_model_preset,
            self.translation_model,
            self.target_language,
            self.translation_key,
            self.translation_key_revealed,
            self.translation_proxy_url,
            self.translation_test_button,
            self.translation_thinking,
            self.temperature,
        ]

        self._add_tab(
            "settings.translation",
            [],
            leading_views=[service_card, api_card],
            advanced_rows=[
                ("translation.thinking", self.translation_thinking),
                ("translation.temperature", self.temperature),
                (
                    "translation.custom_prompt",
                    self.translation_custom_prompt_box,
                ),
            ],
        )
        self.advanced_grids["settings.translation"].rowAtIndex_(
            2
        ).setYPlacement_(NSGridCellPlacementTop)

    @objc.python_method
    def _build_display_tab(self) -> None:
        self.always_on_top = _checkbox()
        self.always_on_top.setTarget_(self)
        self.always_on_top.setAction_("previewDisplay:")

        self.show_timestamps = _checkbox()
        self.show_timestamps.setTarget_(self)
        self.show_timestamps.setAction_("previewDisplay:")

        self.display_mode_popup = _popup(self._display_mode_titles())
        self.display_mode_popup.setTarget_(self)
        self.display_mode_popup.setAction_("previewDisplay:")
        self._bind_tooltip(self.display_mode_popup, "display.mode_help")

        self.background_opacity = (
            NSSlider.sliderWithValue_minValue_maxValue_target_action_(
                82,
                40,
                100,
                self,
                "previewDisplay:",
            )
        )
        self.background_opacity.setContinuous_(True)
        self.background_opacity.widthAnchor().constraintEqualToConstant_(
            CONTROL_WIDTH - 62
        ).setActive_(True)
        self.background_opacity_value = _label("82%")
        self.background_opacity_value.setAlignment_(NSRightTextAlignment)
        self.background_opacity_value.widthAnchor().constraintEqualToConstant_(
            52
        ).setActive_(True)
        opacity_row = NSStackView.stackViewWithViews_(
            [self.background_opacity, self.background_opacity_value]
        )
        opacity_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        opacity_row.setSpacing_(10)

        self.original_font = (
            NSSlider.sliderWithValue_minValue_maxValue_target_action_(
                13,
                10,
                30,
                self,
                "previewDisplay:",
            )
        )
        self.original_font.setContinuous_(True)
        self.original_font.widthAnchor().constraintEqualToConstant_(
            CONTROL_WIDTH - 62
        ).setActive_(True)
        self.original_font_value = _label("13 pt")
        self.original_font_value.setAlignment_(NSRightTextAlignment)
        self.original_font_value.widthAnchor().constraintEqualToConstant_(
            52
        ).setActive_(True)
        original_row = NSStackView.stackViewWithViews_(
            [self.original_font, self.original_font_value]
        )
        original_row.setOrientation_(
            NSUserInterfaceLayoutOrientationHorizontal
        )
        original_row.setSpacing_(10)

        self.translated_font = (
            NSSlider.sliderWithValue_minValue_maxValue_target_action_(
                17,
                10,
                30,
                self,
                "previewDisplay:",
            )
        )
        self.translated_font.setContinuous_(True)
        self.translated_font.widthAnchor().constraintEqualToConstant_(
            CONTROL_WIDTH - 62
        ).setActive_(True)
        self.translated_font_value = _label("17 pt")
        self.translated_font_value.setAlignment_(NSRightTextAlignment)
        self.translated_font_value.widthAnchor().constraintEqualToConstant_(
            52
        ).setActive_(True)
        translated_row = NSStackView.stackViewWithViews_(
            [self.translated_font, self.translated_font_value]
        )
        translated_row.setOrientation_(
            NSUserInterfaceLayoutOrientationHorizontal
        )
        translated_row.setSpacing_(10)

        # Live miniature HUD preview card inside Display pane.
        self.preview_card = SubtitlePreviewCardView.alloc().initWithFrame_(
            NSMakeRect(0, 0, PANE_CONTENT_WIDTH, 76)
        )
        self.preview_card.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.preview_source_label = NSTextField.wrappingLabelWithString_("")
        self.preview_source_label.setLineBreakMode_(NSLineBreakByWordWrapping)
        self.preview_translated_label = NSTextField.wrappingLabelWithString_(
            ""
        )
        self.preview_translated_label.setLineBreakMode_(
            NSLineBreakByWordWrapping
        )
        preview_stack = NSStackView.stackViewWithViews_(
            [self.preview_source_label, self.preview_translated_label]
        )
        preview_stack.setOrientation_(
            NSUserInterfaceLayoutOrientationVertical
        )
        preview_stack.setAlignment_(NSLayoutAttributeLeading)
        preview_stack.setSpacing_(5)
        preview_stack.setDetachesHiddenViews_(True)
        preview_stack.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.preview_card.addSubview_(preview_stack)
        NSLayoutConstraint.activateConstraints_(
            [
                self.preview_card.widthAnchor().constraintEqualToConstant_(
                    PANE_CONTENT_WIDTH
                ),
                preview_stack.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.preview_card.leadingAnchor(),
                    14,
                ),
                preview_stack.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.preview_card.trailingAnchor(),
                    -14,
                ),
                preview_stack.topAnchor().constraintEqualToAnchor_constant_(
                    self.preview_card.topAnchor(),
                    12,
                ),
                preview_stack.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.preview_card.bottomAnchor(),
                    -12,
                ),
            ]
        )

        self.interface_language_popup = _popup(INTERFACE_LANGUAGE_TITLES)
        self.interface_language_popup.selectItemAtIndex_(
            INTERFACE_LANGUAGES.index(self.interface_language)
        )
        self.interface_language_popup.setTarget_(self)
        self.interface_language_popup.setAction_("interfaceLanguageChanged:")
        self._bind_tooltip(
            self.interface_language_popup,
            "display.settings_language_help",
        )

        window_card = self._localized_section_card(
            "display.window",
            [
                self._build_grid(
                    [
                        ("display.always_on_top", self.always_on_top),
                        ("display.background_opacity", opacity_row),
                        ("display.mode", self.display_mode_popup),
                        ("display.show_timestamps", self.show_timestamps),
                    ]
                )
            ],
        )
        typography_card = self._localized_section_card(
            "display.typography",
            [
                self._build_grid(
                    [
                        ("display.original_font", original_row),
                        ("display.translated_font", translated_row),
                    ]
                )
            ],
        )
        preview_section = self._localized_section_card(
            "display.preview",
            [self.preview_card],
        )
        interface_card = self._localized_section_card(
            "display.interface",
            [
                self._build_grid(
                    [
                        (
                            "display.settings_language",
                            self.interface_language_popup,
                        ),
                    ]
                )
            ],
        )

        self._add_tab(
            "settings.display",
            [],
            leading_views=[
                window_card,
                typography_card,
                preview_section,
                interface_card,
            ],
        )

    @objc.python_method
    def _add_tab(
        self,
        identifier: str,
        sections,
        *,
        leading_views=None,
        trailing_views=None,
        advanced_rows=None,
    ) -> None:
        pane = SETTINGS_PANES[identifier]
        page = NSView.alloc().initWithFrame_(NSMakeRect(0, 0, 620, 500))
        scroll_view = NSScrollView.alloc().initWithFrame_(page.bounds())
        scroll_view.setDrawsBackground_(False)
        scroll_view.setHasHorizontalScroller_(False)
        scroll_view.setHasVerticalScroller_(True)
        scroll_view.setAutohidesScrollers_(True)
        scroll_view.setTranslatesAutoresizingMaskIntoConstraints_(False)
        page.addSubview_(scroll_view)

        document = FlippedSettingsDocumentView.alloc().initWithFrame_(
            page.bounds()
        )
        document.setTranslatesAutoresizingMaskIntoConstraints_(False)
        scroll_view.setDocumentView_(document)
        NSLayoutConstraint.activateConstraints_(
            [
                scroll_view.leadingAnchor().constraintEqualToAnchor_(
                    page.leadingAnchor()
                ),
                scroll_view.trailingAnchor().constraintEqualToAnchor_(
                    page.trailingAnchor()
                ),
                scroll_view.topAnchor().constraintEqualToAnchor_(
                    page.topAnchor()
                ),
                scroll_view.bottomAnchor().constraintEqualToAnchor_(
                    page.bottomAnchor()
                ),
                document.widthAnchor().constraintEqualToAnchor_(
                    scroll_view.contentView().widthAnchor()
                ),
                document.heightAnchor().constraintGreaterThanOrEqualToAnchor_(
                    scroll_view.contentView().heightAnchor()
                ),
            ]
        )

        content_views = []
        if leading_views is None:
            content_views.append(
                self._localized_body(pane["description_key"])
            )
        else:
            content_views.extend(leading_views)

        for section_name, rows in sections:
            grid = self._build_grid(rows)
            content_views.append(
                self._localized_section_card(section_name, [grid])
            )

        if trailing_views:
            content_views.extend(trailing_views)

        advanced_card = None
        disclosure = None
        if advanced_rows:
            disclosure = _disclosure_button(
                self,
                identifier,
                title=self._t("common.advanced"),
                description=self._t("common.advanced_description"),
                tooltip=self._t("common.show_advanced"),
            )
            advanced_grid = self._build_grid(advanced_rows)
            advanced_card = _card_container([advanced_grid])
            content_views.extend([disclosure, advanced_card])
            self.advanced_buttons[identifier] = disclosure
            self.advanced_views[identifier] = advanced_card
            self.advanced_grids[identifier] = advanced_grid

        content = NSStackView.stackViewWithViews_(content_views)
        content.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        content.setAlignment_(NSLayoutAttributeLeading)
        content.setSpacing_(12)
        content.setDetachesHiddenViews_(True)
        content.setTranslatesAutoresizingMaskIntoConstraints_(False)
        document.addSubview_(content)
        if advanced_card is not None and disclosure is not None:
            content.setCustomSpacing_afterView_(6, disclosure)
            advanced_card.setHidden_(True)

        document_height = (
            document.heightAnchor().constraintEqualToAnchor_constant_(
                content.heightAnchor(),
                PANE_CONTENT_INSET * 2,
            )
        )
        document_height.setPriority_(750)
        NSLayoutConstraint.activateConstraints_(
            [
                content.leadingAnchor().constraintEqualToAnchor_constant_(
                    document.leadingAnchor(),
                    CARD_SIDE_MARGIN,
                ),
                content.widthAnchor().constraintEqualToConstant_(
                    CARD_OUTER_WIDTH
                ),
                content.topAnchor().constraintEqualToAnchor_constant_(
                    document.topAnchor(),
                    PANE_CONTENT_INSET,
                ),
                document_height,
            ]
        )
        self.pane_contents[identifier] = content
        self.pane_scroll_views[identifier] = scroll_view
        item = NSTabViewItem.alloc().initWithIdentifier_(identifier)
        item.setLabel_(self._t(pane["title_key"]))
        item.setView_(page)
        self.tab_items[identifier] = item
        self.tab_view.addTabViewItem_(item)

    def openChinaAPIKeyGuide_(self, _sender) -> None:
        _open_external_url(FUNASR_API_KEY_GUIDES["china"])

    def openInternationalAPIKeyGuide_(self, _sender) -> None:
        _open_external_url(FUNASR_API_KEY_GUIDES["international"])

    def refreshTargetApps_(self, _sender) -> None:
        self._populate_target_apps(self._selected_target_app_bundle_id())

    def audioCaptureBackendChanged_(self, _sender) -> None:
        if self.loading:
            return
        self._update_transcription_control_states()

    def asrRegionChanged_(self, _sender) -> None:
        if self.loading:
            return
        self.asr_test_generation += 1
        self.asr_test_button.setEnabled_(True)
        self.asr_test_result.setStringValue_("")

    def asrPresetChanged_(self, _sender) -> None:
        if self.loading:
            return
        self.asr_test_generation += 1
        self.asr_test_button.setEnabled_(True)
        self.asr_test_result.setStringValue_("")
        preset = self._selected_asr_preset()
        if preset == "custom":
            self.asr_model.setStringValue_(self.asr_custom_model_draft)
        else:
            self.asr_model.setStringValue_(preset)
        self._update_transcription_control_states()
        if preset == "custom" and self.window.isVisible():
            self.window.makeFirstResponder_(self.asr_model)

    def translationModelPresetChanged_(self, _sender) -> None:
        if self.loading:
            return
        self.translation_test_generation += 1
        self.translation_test_result.setStringValue_("")
        self.translation_test_button.setEnabled_(
            self.translation_enabled.state() == NSControlStateValueOn
        )
        provider = self.active_translation_provider
        preset = self._selected_translation_model_preset()
        was_hidden = self.translation_model.isHidden()
        if preset == "custom":
            self.translation_model.setStringValue_(
                self.translation_custom_model_drafts.get(provider, "")
            )
            self.translation_model.setHidden_(False)
        else:
            self.translation_model.setStringValue_(preset)
            self.translation_model.setHidden_(True)
        self._refresh_translation_model_help()
        if (
            was_hidden != self.translation_model.isHidden()
            and self.current_pane_identifier == "settings.translation"
        ):
            self.pane_contents["settings.translation"].layoutSubtreeIfNeeded()
            self._resize_for_pane(
                self._height_for_pane("settings.translation"),
                animate=self.window.isVisible(),
            )
        if preset == "custom" and self.window.isVisible():
            self.window.makeFirstResponder_(self.translation_model)

    def semanticPunctuationChanged_(self, _sender) -> None:
        if self.loading:
            return
        self._update_transcription_control_states()

    def translationEnabledChanged_(self, _sender) -> None:
        if self.loading:
            return
        self.translation_test_generation += 1
        self.translation_test_result.setStringValue_("")
        self._update_translation_control_states()
        self._update_display_preview_card()

    def interfaceLanguageChanged_(self, _sender) -> None:
        if self.loading:
            return
        language = INTERFACE_LANGUAGES[
            self.interface_language_popup.indexOfSelectedItem()
        ]
        if language == self.interface_language:
            return
        self.interface_language = language
        self.store.save_interface_language(language)
        self._apply_language()
        if self.language_changed_callback is not None:
            self.language_changed_callback(language)

    def toggleAdvanced_(self, sender) -> None:
        identifier = str(sender.identifier())
        advanced_view = self.advanced_views[identifier]
        self._set_advanced_expanded(
            identifier,
            advanced_view.isHidden(),
            animate=self.window.isVisible(),
        )

    @objc.python_method
    def _set_advanced_expanded(
        self,
        identifier: str,
        expanded: bool,
        *,
        animate: bool,
    ) -> None:
        advanced_view = self.advanced_views[identifier]
        advanced_view.setHidden_(not expanded)
        button = self.advanced_buttons[identifier]
        button.setImage_(
            _disclosure_image(
                expanded,
                self._t("common.advanced_description"),
            )
        )
        button.setToolTip_(
            self._t(
                "common.hide_advanced"
                if expanded
                else "common.show_advanced"
            )
        )
        self.pane_contents[identifier].layoutSubtreeIfNeeded()
        if self.current_pane_identifier == identifier:
            self._resize_for_pane(
                self._height_for_pane(identifier),
                animate=animate,
            )

    @objc.python_method
    def show(self) -> None:
        if self.window.isVisible():
            self.window.makeKeyAndOrderFront_(None)
            return
        self._load()
        self._select_pane(
            self.current_pane_identifier,
            animate=False,
        )
        self.window.makeKeyAndOrderFront_(None)
        self.window.makeFirstResponder_(None)

    @objc.python_method
    def set_always_on_top(self, enabled: bool) -> None:
        self.always_on_top.setState_(
            NSControlStateValueOn if enabled else 0
        )

    @objc.python_method
    def set_display_mode(self, mode: str) -> None:
        if mode in DISPLAY_MODES:
            self.display_mode_popup.selectItemAtIndex_(
                DISPLAY_MODES.index(mode)
            )
            self._update_display_preview_card()

    @objc.python_method
    def _selected_target_app_bundle_id(self) -> str:
        item = self.target_app_popup.selectedItem()
        if item is not None:
            represented = item.representedObject()
            if represented is not None:
                return str(represented)
        index = self.target_app_popup.indexOfSelectedItem()
        if 0 <= index < len(self.target_app_bundle_ids):
            return self.target_app_bundle_ids[index]
        return ""

    @objc.python_method
    def _custom_prompt_value(self) -> str:
        return str(self.translation_custom_prompt.string()).strip()

    @objc.python_method
    def _set_custom_prompt_value(self, value: str) -> None:
        self.translation_custom_prompt.setString_(value or "")
        self.translation_custom_prompt.setNeedsDisplay_(True)

    @objc.python_method
    def _update_transcription_control_states(self) -> None:
        preset = self._selected_asr_preset()
        was_model_hidden = self.asr_model.isHidden()
        self.asr_model.setHidden_(preset != "custom")
        self._refresh_asr_model_help()

        model = self.asr_model.stringValue().strip()
        semantic_ok = supports_semantic_punctuation(model)
        was_semantic_hidden = self.semantic_punctuation.isHidden()
        self.semantic_punctuation.setEnabled_(semantic_ok)
        self.semantic_punctuation.setHidden_(not semantic_ok)

        vad_model_ok = supports_vad_model(model)
        self.vad_model_popup.setEnabled_(vad_model_ok)
        vad_row = self.transcription_advanced_rows.get(
            "transcription.vad_model"
        )
        was_vad_hidden = vad_row.isHidden() if vad_row is not None else False
        if vad_row is not None:
            vad_row.setHidden_(not vad_model_ok)

        use_semantic = bool(
            semantic_ok
            and self.semantic_punctuation.state() == NSControlStateValueOn
        )
        vad_knobs_enabled = not use_semantic
        self.max_silence.setEnabled_(vad_knobs_enabled)
        self.multi_threshold.setEnabled_(vad_knobs_enabled)

        is_native = (
            AUDIO_CAPTURE_BACKENDS[
                self.audio_capture_backend.indexOfSelectedItem()
            ]
            == "native"
        )
        self.target_app_popup.setEnabled_(is_native)
        self.refresh_apps_button.setEnabled_(is_native)

        visibility_changed = (
            was_model_hidden != self.asr_model.isHidden()
            or was_semantic_hidden != self.semantic_punctuation.isHidden()
            or (
                vad_row is not None
                and was_vad_hidden != vad_row.isHidden()
            )
        )
        if (
            visibility_changed
            and not self.loading
            and self.current_pane_identifier == "settings.transcription"
        ):
            self.pane_contents["settings.transcription"].layoutSubtreeIfNeeded()
            self._resize_for_pane(
                self._height_for_pane("settings.transcription"),
                animate=self.window.isVisible(),
            )

    @objc.python_method
    def _update_translation_control_states(self) -> None:
        enabled = (
            self.translation_enabled.state() == NSControlStateValueOn
        )
        for control in self.translation_dependent_controls:
            control.setEnabled_(enabled)
        self.translation_custom_prompt.setEditable_(enabled)
        self.translation_custom_prompt.setSelectable_(enabled)
        self.translation_custom_prompt.setTextColor_(
            NSColor.labelColor()
            if enabled
            else NSColor.disabledControlTextColor()
        )
        provider = self.active_translation_provider
        key_val = self._current_credential_value(
            self.translation_key,
            self.translation_key_revealed,
        )
        self.translation_key_visibility.setEnabled_(
            enabled
            and (
                self.translation_key_exists.get(provider, False)
                or bool(key_val)
            )
        )

    @objc.python_method
    def _sync_asr_preset_from_model(self) -> None:
        model = self.asr_model.stringValue().strip()
        if model in ASR_PRESET_ORDER and model != "custom":
            self.asr_model_preset.selectItemAtIndex_(
                ASR_PRESET_ORDER.index(model)
            )
        else:
            self.asr_model_preset.selectItemAtIndex_(
                ASR_PRESET_ORDER.index("custom")
            )

    @objc.python_method
    def _load(self) -> None:
        self.loading = True
        self.display_preview_dirty = False
        self.asr_test_generation += 1
        self.translation_test_generation += 1
        self.asr_test_button.setEnabled_(True)
        self.asr_test_result.setStringValue_("")
        self.translation_test_result.setStringValue_("")
        preferences = self.store.load()
        self.audio_capture_backend.selectItemAtIndex_(
            AUDIO_CAPTURE_BACKENDS.index(preferences.audio_capture_backend)
        )
        self._populate_target_apps(preferences.audio_target_app_bundle_id)
        self.asr_model.setStringValue_(preferences.funasr_realtime_model)
        self._sync_asr_preset_from_model()
        self.asr_custom_model_draft = (
            preferences.funasr_realtime_model
            if self._selected_asr_preset() == "custom"
            else ""
        )
        self.asr_proxy_url.setStringValue_(
            preferences.funasr_realtime_proxy_url
        )
        region, parsed_workspace = parse_dashscope_ws_url(
            preferences.funasr_realtime_ws_url
        )
        workspace_id = (
            preferences.funasr_realtime_workspace_id or parsed_workspace
        )
        self.asr_region.selectItemAtIndex_(FUNASR_REGION_ORDER.index(region))
        self.asr_workspace_id.setStringValue_(workspace_id)
        vad_model = (
            preferences.funasr_realtime_vad_model
            if preferences.funasr_realtime_vad_model in VAD_MODEL_ORDER
            else ""
        )
        self.vad_model_popup.selectItemAtIndex_(
            VAD_MODEL_ORDER.index(vad_model)
        )
        self.vocabulary_id_field.setStringValue_(
            preferences.funasr_realtime_vocabulary_id
        )
        self.source_language.setStringValue_(preferences.source_language)
        self.semantic_punctuation.setState_(
            NSControlStateValueOn
            if preferences.funasr_realtime_semantic_punctuation
            else 0
        )
        self.max_silence.setStringValue_(
            str(preferences.funasr_realtime_max_sentence_silence)
        )
        self.multi_threshold.setState_(
            NSControlStateValueOn
            if preferences.funasr_realtime_multi_threshold
            else 0
        )
        self.asr_key_exists = self.store.has_asr_key()
        self.asr_key_original = None
        self.asr_key_dirty = False
        self._display_credential(
            self.asr_key,
            self.asr_key_revealed,
            self.asr_key_visibility,
            self.asr_key_status,
            exists=self.asr_key_exists,
            value="",
            original=None,
        )
        self._update_transcription_control_states()

        self.translation_enabled.setState_(
            NSControlStateValueOn if preferences.translation_enabled else 0
        )
        provider_title = PROVIDER_TITLES.get(
            preferences.translation_provider,
            "Custom",
        )
        self.translation_provider.selectItemAtIndex_(
            PROVIDER_ORDER.index(provider_title)
        )
        self.active_translation_provider = (
            TRANSLATION_PROVIDERS[provider_title]["id"]
        )
        self.translation_base_url.setStringValue_(preferences.api_base_url)
        self.translation_proxy_url.setStringValue_(
            preferences.translation_proxy_url
        )
        self.translation_model.setStringValue_(preferences.model)
        self.translation_base_url_drafts = {
            self.active_translation_provider: preferences.api_base_url
        }
        self.translation_model_drafts = {
            self.active_translation_provider: preferences.model
        }
        self.translation_custom_model_drafts = {}
        self.translation_extra_body_drafts = {
            self.active_translation_provider: (
                preferences.translation_extra_body_json
            )
        }
        self.translation_thinking_drafts = {
            self.active_translation_provider: preferences.translation_thinking
        }
        self.translation_thinking.selectItemAtIndex_(
            THINKING_OPTIONS.index(preferences.translation_thinking)
        )
        self.target_language.setStringValue_(preferences.target_lang)
        self.temperature.setStringValue_(
            f"{preferences.translation_temperature:g}"
        )
        self._set_custom_prompt_value(preferences.translation_custom_prompt)
        translation_key_exists = self.store.has_translation_key(
            self.active_translation_provider
        )
        self.translation_key_exists = {
            self.active_translation_provider: translation_key_exists
        }
        self.translation_key_drafts = {self.active_translation_provider: ""}
        self.translation_key_originals = {
            self.active_translation_provider: None
        }
        self.translation_key_dirty = {self.active_translation_provider: False}
        self._display_credential(
            self.translation_key,
            self.translation_key_revealed,
            self.translation_key_visibility,
            self.translation_key_status,
            exists=translation_key_exists,
            value="",
            original=None,
        )
        legacy_custom_url = False
        if provider_title != "Custom":
            saved_url = preferences.api_base_url.strip().rstrip("/")
            official_url = (
                TRANSLATION_PROVIDERS[provider_title]["base_url"].rstrip("/")
            )
            legacy_custom_url = bool(saved_url and saved_url != official_url)
        self._populate_translation_model_presets(
            provider_title,
            preferences.model,
            show_base_url=legacy_custom_url,
        )
        self._update_translation_control_states()

        self.always_on_top.setState_(
            NSControlStateValueOn if preferences.always_on_top else 0
        )
        self.show_timestamps.setState_(
            NSControlStateValueOn if preferences.show_timestamps else 0
        )
        self.display_mode_popup.selectItemAtIndex_(
            DISPLAY_MODES.index(preferences.display_mode)
        )
        self.background_opacity.setDoubleValue_(
            preferences.background_opacity * 100
        )
        self.original_font.setIntegerValue_(preferences.original_font_size)
        self.translated_font.setIntegerValue_(preferences.translated_font_size)
        self.interface_language_popup.selectItemAtIndex_(
            INTERFACE_LANGUAGES.index(self.interface_language)
        )
        self._update_font_labels()
        self._update_display_preview_card()
        self._set_status("", error=False)
        self.loading = False

    def translationProviderChanged_(self, _sender) -> None:
        if self.loading:
            return
        self.translation_test_generation += 1
        self.translation_test_result.setStringValue_("")
        self._stash_translation_key()
        prev = self.active_translation_provider
        self.translation_thinking_drafts[prev] = THINKING_OPTIONS[
            self.translation_thinking.indexOfSelectedItem()
        ]
        self.translation_base_url_drafts[prev] = (
            self.translation_base_url.stringValue().strip()
        )
        self.translation_model_drafts[prev] = (
            self.translation_model.stringValue().strip()
        )

        title = self._selected_provider_title()
        preset = TRANSLATION_PROVIDERS[title]
        provider = preset["id"]
        self.active_translation_provider = provider
        thinking = self.translation_thinking_drafts.setdefault(
            provider,
            THINKING_DEFAULTS[provider],
        )
        self.translation_thinking.selectItemAtIndex_(
            THINKING_OPTIONS.index(thinking)
        )
        show_base_url = False
        if title != "Custom":
            base_url = self.translation_base_url_drafts.setdefault(
                provider,
                preset["base_url"],
            )
            model = self.translation_model_drafts.setdefault(
                provider,
                preset["model"],
            )
            self.translation_base_url.setStringValue_(base_url)
            self.translation_model.setStringValue_(model)
            show_base_url = bool(
                base_url.strip()
                and base_url.strip().rstrip("/")
                != preset["base_url"].rstrip("/")
            )
        else:
            base_url = self.translation_base_url_drafts.get(provider, "")
            model = self.translation_model_drafts.get(provider, "")
            self.translation_base_url.setStringValue_(base_url)
            self.translation_model.setStringValue_(model)

        if provider not in self.translation_key_drafts:
            self.translation_key_exists[
                provider
            ] = self.store.has_translation_key(provider)
            self.translation_key_drafts[provider] = ""
            self.translation_key_originals[provider] = None
            self.translation_key_dirty[provider] = False
        self._display_credential(
            self.translation_key,
            self.translation_key_revealed,
            self.translation_key_visibility,
            self.translation_key_status,
            exists=self.translation_key_exists[provider],
            value=self.translation_key_drafts[provider],
            original=self.translation_key_originals[provider],
            dirty=self.translation_key_dirty[provider],
        )
        self._populate_translation_model_presets(
            title,
            model,
            show_base_url=show_base_url,
        )
        self._update_translation_control_states()

    @objc.python_method
    def _display_credential(
        self,
        secure,
        revealed,
        visibility,
        status,
        *,
        exists: bool,
        value: str,
        original: str | None,
        dirty: bool = False,
    ) -> None:
        revealed.setStringValue_("")
        revealed.setHidden_(True)
        secure.setHidden_(False)
        secure.setStringValue_(value)
        secure.setPlaceholderString_(
            SAVED_KEY_PLACEHOLDER
            if exists and not value and not dirty
            else ""
        )
        visibility.setEnabled_(exists or bool(value))
        self._set_visibility_button(visibility, revealed=False)
        self._set_credential_status_text(
            status,
            self._credential_status(exists, value, original, dirty),
        )

    @objc.python_method
    def _credential_status(
        self,
        exists: bool,
        value: str,
        original: str | None,
        dirty: bool,
    ) -> str:
        if dirty and not value and exists:
            return self._t("common.remove_key_on_save")
        if original is not None and value == original:
            return ""
        if value:
            if exists:
                return self._t("common.replace_saved_key")
            return self._t("common.save_new_key")
        return ""

    @objc.python_method
    def _set_visibility_button(self, button, *, revealed: bool) -> None:
        symbol = "eye.slash" if revealed else "eye"
        description = self._t(
            "common.hide_api_key" if revealed else "common.show_api_key"
        )
        button.setImage_(
            NSImage.imageWithSystemSymbolName_accessibilityDescription_(
                symbol,
                description,
            )
        )
        button.setToolTip_(description)
        button.setAccessibilityLabel_(description)

    @objc.python_method
    def _current_credential_value(self, secure, revealed) -> str:
        if revealed.isHidden():
            return secure.stringValue()
        return revealed.stringValue()

    @objc.python_method
    def _reveal_credential(self, secure, revealed, visibility) -> None:
        revealed.setStringValue_(secure.stringValue())
        secure.setStringValue_("")
        secure.setHidden_(True)
        revealed.setHidden_(False)
        self._set_visibility_button(visibility, revealed=True)
        self.window.makeFirstResponder_(revealed)

    @objc.python_method
    def _hide_credential(self, secure, revealed, visibility) -> None:
        secure.setStringValue_(revealed.stringValue())
        revealed.setStringValue_("")
        revealed.setHidden_(True)
        secure.setHidden_(False)
        self._set_visibility_button(visibility, revealed=False)
        self.window.makeFirstResponder_(secure)

    @objc.python_method
    def _stash_translation_key(self) -> None:
        provider = self.active_translation_provider
        value = self._current_credential_value(
            self.translation_key,
            self.translation_key_revealed,
        )
        original = self.translation_key_originals.get(provider)
        if original is not None and value == original:
            value = ""
            original = None
            self.translation_key_dirty[provider] = False
        self.translation_key_drafts[provider] = value
        self.translation_key_originals[provider] = original

    def toggleASRKeyVisibility_(self, _sender) -> None:
        if not self.asr_key_revealed.isHidden():
            value = self.asr_key_revealed.stringValue()
            self._hide_credential(
                self.asr_key,
                self.asr_key_revealed,
                self.asr_key_visibility,
            )
            if (
                self.asr_key_original is not None
                and value == self.asr_key_original
            ):
                self.asr_key_original = None
                self.asr_key_dirty = False
                self._display_credential(
                    self.asr_key,
                    self.asr_key_revealed,
                    self.asr_key_visibility,
                    self.asr_key_status,
                    exists=self.asr_key_exists,
                    value="",
                    original=None,
                )
            return
        if not self.asr_key.stringValue() and self.asr_key_exists:
            try:
                value = self.store.asr_key() or ""
            except Exception as exc:
                self._set_status(str(exc), error=True)
                return
            if not value:
                self.asr_key_exists = False
                self.asr_key_original = None
                self.asr_key_dirty = False
                self._display_credential(
                    self.asr_key,
                    self.asr_key_revealed,
                    self.asr_key_visibility,
                    self.asr_key_status,
                    exists=False,
                    value="",
                    original=None,
                )
                return
            self.asr_key_original = value
            self.asr_key.setStringValue_(value)
        if self.asr_key.stringValue():
            self._reveal_credential(
                self.asr_key,
                self.asr_key_revealed,
                self.asr_key_visibility,
            )

    def toggleTranslationKeyVisibility_(self, _sender) -> None:
        if not self.translation_key_revealed.isHidden():
            provider = self.active_translation_provider
            value = self.translation_key_revealed.stringValue()
            self._hide_credential(
                self.translation_key,
                self.translation_key_revealed,
                self.translation_key_visibility,
            )
            if (
                self.translation_key_originals[provider] is not None
                and value == self.translation_key_originals[provider]
            ):
                self.translation_key_originals[provider] = None
                self.translation_key_dirty[provider] = False
                self._display_credential(
                    self.translation_key,
                    self.translation_key_revealed,
                    self.translation_key_visibility,
                    self.translation_key_status,
                    exists=self.translation_key_exists[provider],
                    value="",
                    original=None,
                )
            return
        provider = self.active_translation_provider
        if (
            not self.translation_key.stringValue()
            and self.translation_key_exists[provider]
        ):
            try:
                value = self.store.translation_key(provider) or ""
            except Exception as exc:
                self._set_status(str(exc), error=True)
                return
            if not value:
                self.translation_key_exists[provider] = False
                self.translation_key_originals[provider] = None
                self.translation_key_dirty[provider] = False
                self._display_credential(
                    self.translation_key,
                    self.translation_key_revealed,
                    self.translation_key_visibility,
                    self.translation_key_status,
                    exists=False,
                    value="",
                    original=None,
                )
                return
            self.translation_key_originals[provider] = value
            self.translation_key.setStringValue_(value)
        if self.translation_key.stringValue():
            self._reveal_credential(
                self.translation_key,
                self.translation_key_revealed,
                self.translation_key_visibility,
            )

    def controlTextDidChange_(self, notification) -> None:
        field = notification.object()
        if field is self.asr_model:
            self.asr_custom_model_draft = field.stringValue().strip()
            self.asr_test_generation += 1
            self.asr_test_button.setEnabled_(True)
            self.asr_test_result.setStringValue_("")
            self._update_transcription_control_states()
            return
        if field in (self.asr_proxy_url, self.asr_workspace_id):
            self.asr_test_generation += 1
            self.asr_test_button.setEnabled_(True)
            self.asr_test_result.setStringValue_("")
            return
        if field is self.translation_model:
            self.translation_custom_model_drafts[
                self.active_translation_provider
            ] = field.stringValue().strip()
            self.translation_test_generation += 1
            self.translation_test_result.setStringValue_("")
            self.translation_test_button.setEnabled_(
                self.translation_enabled.state() == NSControlStateValueOn
            )
            return
        if field in (self.translation_base_url, self.translation_proxy_url):
            self.translation_test_generation += 1
            self.translation_test_result.setStringValue_("")
            self.translation_test_button.setEnabled_(
                self.translation_enabled.state() == NSControlStateValueOn
            )
            return
        if field in (self.asr_key, self.asr_key_revealed):
            self.asr_test_generation += 1
            self.asr_test_button.setEnabled_(True)
            self.asr_test_result.setStringValue_("")
            value = field.stringValue()
            self.asr_key_dirty = True
            self.asr_key.setPlaceholderString_("")
            self.asr_key_visibility.setEnabled_(
                self.asr_key_exists or bool(value)
            )
            self._set_credential_status_text(
                self.asr_key_status,
                self._credential_status(
                    self.asr_key_exists,
                    value,
                    self.asr_key_original,
                    self.asr_key_dirty,
                ),
            )
        elif field in (
            self.translation_key,
            self.translation_key_revealed,
        ):
            self.translation_test_generation += 1
            self.translation_test_result.setStringValue_("")
            self.translation_test_button.setEnabled_(
                self.translation_enabled.state() == NSControlStateValueOn
            )
            provider = self.active_translation_provider
            value = field.stringValue()
            self.translation_key_dirty[provider] = True
            self.translation_key.setPlaceholderString_("")
            self.translation_key_visibility.setEnabled_(
                self.translation_key_exists[provider] or bool(value)
            )
            self._set_credential_status_text(
                self.translation_key_status,
                self._credential_status(
                    self.translation_key_exists[provider],
                    value,
                    self.translation_key_originals[provider],
                    self.translation_key_dirty[provider],
                ),
            )

    def previewDisplay_(self, _sender) -> None:
        self._update_font_labels()
        self._update_display_preview_card()
        if self.loading:
            return
        self.display_preview_dirty = True
        current = self.store.load()
        preview = replace(
            current,
            always_on_top=self.always_on_top.state() == NSControlStateValueOn,
            background_opacity=self.background_opacity.doubleValue() / 100,
            original_font_size=self.original_font.integerValue(),
            translated_font_size=self.translated_font.integerValue(),
            display_mode=DISPLAY_MODES[
                self.display_mode_popup.indexOfSelectedItem()
            ],
            show_timestamps=self.show_timestamps.state()
            == NSControlStateValueOn,
        )
        self.saved_callback(preview, False)

    @objc.python_method
    def _update_font_labels(self) -> None:
        self.background_opacity_value.setStringValue_(
            f"{self.background_opacity.integerValue()}%"
        )
        self.original_font_value.setStringValue_(
            f"{self.original_font.integerValue()} pt"
        )
        self.translated_font_value.setStringValue_(
            f"{self.translated_font.integerValue()} pt"
        )

    @objc.python_method
    def _update_display_preview_card(self) -> None:
        opacity = self.background_opacity.doubleValue() / 100.0
        orig_pt = max(10, self.original_font.integerValue())
        trans_pt = max(10, self.translated_font.integerValue())
        mode = DISPLAY_MODES[self.display_mode_popup.indexOfSelectedItem()]
        effective_mode = (
            "original"
            if self.translation_enabled.state() != NSControlStateValueOn
            else mode
        )
        show_ts = self.show_timestamps.state() == NSControlStateValueOn

        self.preview_card.opacity = opacity
        self.preview_card.setNeedsDisplay_(True)

        show_source = effective_mode in ("bilingual", "original")
        show_translated = effective_mode in ("bilingual", "translated")
        self.preview_source_label.setHidden_(not show_source)
        self.preview_translated_label.setHidden_(not show_translated)

        white = NSColor.whiteColor()
        ts_font = NSFont.monospacedDigitSystemFontOfSize_weight_(
            10.5,
            NSFontWeightMedium,
        )
        ts_color = white.colorWithAlphaComponent_(0.34)
        if show_source:
            src_font = (
                NSFont.systemFontOfSize_weight_(orig_pt, NSFontWeightMedium)
                if effective_mode == "original"
                else NSFont.systemFontOfSize_(orig_pt)
            )
            src_color = (
                white
                if effective_mode == "original"
                else white.colorWithAlphaComponent_(0.72)
            )
            src_text = NSMutableAttributedString.alloc().init()
            if show_ts:
                src_text.appendAttributedString_(
                    NSMutableAttributedString.alloc().initWithString_attributes_(
                        "14:55:49  ",
                        {
                            NSFontAttributeName: ts_font,
                            NSForegroundColorAttributeName: ts_color,
                        },
                    )
                )
            src_text.appendAttributedString_(
                NSMutableAttributedString.alloc().initWithString_attributes_(
                    self._t("display.preview_original"),
                    {
                        NSFontAttributeName: src_font,
                        NSForegroundColorAttributeName: src_color,
                    },
                )
            )
            self.preview_source_label.setAttributedStringValue_(src_text)

        if show_translated:
            tr_font = NSFont.systemFontOfSize_weight_(
                trans_pt,
                NSFontWeightSemibold,
            )
            tr_text = NSMutableAttributedString.alloc().init()
            if effective_mode == "translated" and show_ts:
                tr_text.appendAttributedString_(
                    NSMutableAttributedString.alloc().initWithString_attributes_(
                        "14:55:49  ",
                        {
                            NSFontAttributeName: ts_font,
                            NSForegroundColorAttributeName: ts_color,
                        },
                    )
                )
            tr_text.appendAttributedString_(
                NSMutableAttributedString.alloc().initWithString_attributes_(
                    self._t("display.preview_translated"),
                    {
                        NSFontAttributeName: tr_font,
                        NSForegroundColorAttributeName: white,
                    },
                )
            )
            self.preview_translated_label.setAttributedStringValue_(tr_text)

    @objc.python_method
    def _parse_int_field(self, field, validation_key: str) -> int:
        raw = field.stringValue().strip()
        if not raw:
            return 0
        try:
            return int(raw)
        except ValueError:
            raise ValueError(self._t(validation_key)) from None

    @objc.python_method
    def _parse_float_field(self, field, validation_key: str) -> float:
        raw = field.stringValue().strip()
        if not raw:
            raise ValueError(self._t(validation_key))
        try:
            return float(raw)
        except ValueError:
            raise ValueError(self._t(validation_key)) from None

    @objc.python_method
    def _proxy_url_from_field(self, field, validation_key: str) -> str:
        value = field.stringValue().strip()
        try:
            return normalize_http_proxy(value) or ""
        except ValueError:
            raise ValueError(self._t(validation_key)) from None

    @objc.python_method
    def _workspace_id_from_field(self) -> str:
        raw = self.asr_workspace_id.stringValue().strip()
        try:
            return normalize_workspace_id(raw)
        except ValueError:
            raise ValueError(self._t("validation.workspace_id")) from None

    @objc.python_method
    def _translation_fields_validated(self, current, *, require_complete: bool):
        if not require_complete:
            return {
                "provider_id": current.translation_provider,
                "base_url": current.api_base_url,
                "proxy_url": current.translation_proxy_url,
                "model": current.model,
                "target_lang": current.target_lang,
                "thinking": current.translation_thinking,
                "temperature": current.translation_temperature,
                "extra_body": current.translation_extra_body_json,
                "custom_prompt": current.translation_custom_prompt,
            }
        provider_title = self._selected_provider_title()
        provider = TRANSLATION_PROVIDERS[provider_title]
        if (
            provider_title != "Custom"
            and self.translation_base_url_group.isHidden()
        ):
            base_url = provider["base_url"]
        else:
            base_url = self.translation_base_url.stringValue().strip()
            if provider_title != "Custom" and not base_url:
                base_url = provider["base_url"]
        translation_model = self.translation_model.stringValue().strip()
        target_language = self.target_language.stringValue().strip()
        translation_proxy_url = self._proxy_url_from_field(
            self.translation_proxy_url,
            "validation.translation_proxy",
        )
        temperature = self._parse_float_field(
            self.temperature,
            "validation.temperature",
        )
        if provider_title == "Custom" and not base_url:
            raise ValueError(self._t("validation.translation_base_url"))
        if not translation_model:
            raise ValueError(self._t("validation.translation_model"))
        if not target_language:
            raise ValueError(self._t("validation.target_language"))
        if not 0 <= temperature <= 2:
            raise ValueError(self._t("validation.temperature"))
        custom_fallback = (
            current.translation_extra_body_json
            if current.translation_provider == "custom"
            else ""
        )
        extra_body = _provider_extra_body(
            provider_title,
            translation_model,
            self.translation_extra_body_drafts.get("custom", custom_fallback),
        )
        if extra_body:
            try:
                parsed = json.loads(extra_body)
            except json.JSONDecodeError:
                raise ValueError(self._t("validation.extra_body")) from None
            if not isinstance(parsed, dict):
                raise ValueError(self._t("validation.extra_body"))
        return {
            "provider_id": provider["id"],
            "base_url": base_url,
            "proxy_url": translation_proxy_url,
            "model": translation_model,
            "target_lang": target_language,
            "thinking": THINKING_OPTIONS[
                self.translation_thinking.indexOfSelectedItem()
            ],
            "temperature": temperature,
            "extra_body": extra_body,
            "custom_prompt": self._custom_prompt_value(),
        }

    def saveSettings_(self, _sender) -> None:
        try:
            preferences = self._preferences_from_fields()
            self.store.save(preferences)
            asr_value = self._current_credential_value(
                self.asr_key,
                self.asr_key_revealed,
            ).strip()
            if self.asr_key_dirty and not asr_value:
                if self.asr_key_exists:
                    self.store.save_asr_key("")
                    self.asr_key_exists = False
            elif asr_value and (
                self.asr_key_original is None
                or asr_value != self.asr_key_original
            ):
                self.store.save_asr_key(asr_value)
                self.asr_key_exists = True

            if preferences.translation_enabled:
                self._stash_translation_key()
                for provider, value in self.translation_key_drafts.items():
                    normalized = value.strip()
                    original = self.translation_key_originals.get(provider)
                    if (
                        self.translation_key_dirty[provider]
                        and not normalized
                    ):
                        if self.translation_key_exists[provider]:
                            self.store.save_translation_key(provider, "")
                            self.translation_key_exists[provider] = False
                    elif normalized and (
                        original is None or normalized != original
                    ):
                        self.store.save_translation_key(provider, normalized)
                        self.translation_key_exists[provider] = True
        except Exception as exc:
            self._set_status(str(exc), error=True)
            return

        self.display_preview_dirty = False
        self.asr_key_original = None
        self.asr_key_dirty = False
        self._display_credential(
            self.asr_key,
            self.asr_key_revealed,
            self.asr_key_visibility,
            self.asr_key_status,
            exists=self.asr_key_exists,
            value="",
            original=None,
        )
        if preferences.translation_enabled:
            self.translation_key_drafts = {
                provider: "" for provider in self.translation_key_exists
            }
            self.translation_key_originals = {
                provider: None for provider in self.translation_key_exists
            }
            self.translation_key_dirty = {
                provider: False for provider in self.translation_key_exists
            }
            self._display_credential(
                self.translation_key,
                self.translation_key_revealed,
                self.translation_key_visibility,
                self.translation_key_status,
                exists=self.translation_key_exists[
                    self.active_translation_provider
                ],
                value="",
                original=None,
            )
        self._update_translation_control_states()
        self.saved_callback(preferences, True)
        self._set_status(self._t("common.saved_message"), error=False)

    @objc.python_method
    def _preferences_from_fields(self):
        current = self.store.load()
        model = self.asr_model.stringValue().strip()
        region = FUNASR_REGION_ORDER[self.asr_region.indexOfSelectedItem()]
        workspace_id = self._workspace_id_from_field()
        url = resolve_dashscope_ws_url(region, workspace_id)
        source_language = self.source_language.stringValue().strip() or "auto"
        asr_proxy_url = self._proxy_url_from_field(
            self.asr_proxy_url,
            "validation.funasr_proxy",
        )
        if not model:
            raise ValueError(self._t("validation.funasr_model"))
        semantic_ok = supports_semantic_punctuation(model)
        use_semantic = bool(
            semantic_ok
            and self.semantic_punctuation.state() == NSControlStateValueOn
        )
        if use_semantic:
            max_silence = current.funasr_realtime_max_sentence_silence
        else:
            max_silence = self._parse_int_field(
                self.max_silence,
                "validation.maximum_silence",
            )
            if max_silence != 0 and not 200 <= max_silence <= 6000:
                raise ValueError(self._t("validation.maximum_silence"))

        translation_enabled = (
            self.translation_enabled.state() == NSControlStateValueOn
        )
        translation = self._translation_fields_validated(
            current,
            require_complete=translation_enabled,
        )
        return replace(
            current,
            audio_capture_backend=AUDIO_CAPTURE_BACKENDS[
                self.audio_capture_backend.indexOfSelectedItem()
            ],
            audio_target_app_bundle_id=self._selected_target_app_bundle_id(),
            funasr_realtime_model=model,
            funasr_realtime_ws_url=url,
            funasr_realtime_workspace_id=workspace_id,
            funasr_realtime_proxy_url=asr_proxy_url,
            source_language=source_language,
            funasr_realtime_semantic_punctuation=(
                self.semantic_punctuation.state() == NSControlStateValueOn
            ),
            funasr_realtime_max_sentence_silence=max_silence,
            funasr_realtime_multi_threshold=(
                self.multi_threshold.state() == NSControlStateValueOn
            ),
            funasr_realtime_vad_model=VAD_MODEL_ORDER[
                self.vad_model_popup.indexOfSelectedItem()
            ],
            funasr_realtime_vocabulary_id=(
                self.vocabulary_id_field.stringValue().strip()
            ),
            translation_enabled=translation_enabled,
            translation_provider=translation["provider_id"],
            api_base_url=translation["base_url"],
            translation_proxy_url=translation["proxy_url"],
            model=translation["model"],
            translation_thinking=translation["thinking"],
            target_lang=translation["target_lang"],
            translation_temperature=translation["temperature"],
            translation_extra_body_json=translation["extra_body"],
            translation_custom_prompt=translation["custom_prompt"],
            always_on_top=(
                self.always_on_top.state() == NSControlStateValueOn
            ),
            background_opacity=self.background_opacity.doubleValue() / 100,
            original_font_size=self.original_font.integerValue(),
            translated_font_size=self.translated_font.integerValue(),
            display_mode=DISPLAY_MODES[
                self.display_mode_popup.indexOfSelectedItem()
            ],
            show_timestamps=(
                self.show_timestamps.state() == NSControlStateValueOn
            ),
        )

    def testASR_(self, _sender) -> None:
        region = FUNASR_REGION_ORDER[self.asr_region.indexOfSelectedItem()]
        try:
            workspace_id = self._workspace_id_from_field()
            url = resolve_dashscope_ws_url(region, workspace_id)
            model = self.asr_model.stringValue().strip()
            if not model:
                raise ValueError(self._t("validation.funasr_model"))
            proxy_url = self._proxy_url_from_field(
                self.asr_proxy_url,
                "validation.funasr_proxy",
            )
            api_key = self._current_credential_value(
                self.asr_key,
                self.asr_key_revealed,
            ).strip()
            if not api_key and self.asr_key_exists and not self.asr_key_dirty:
                api_key = self.store.asr_key() or ""
        except Exception as exc:
            self._set_test_result(
                self.asr_test_result,
                str(exc),
                error=True,
            )
            return
        if not api_key:
            self._set_test_result(
                self.asr_test_result,
                self._t("common.enter_api_key"),
                error=True,
            )
            return
        self.asr_test_generation += 1
        generation = self.asr_test_generation
        self.asr_test_button.setEnabled_(False)
        self._set_test_result(
            self.asr_test_result,
            self._t("common.testing"),
            error=False,
        )

        def run():
            try:
                result = test_funasr_connection(
                    url,
                    api_key,
                    proxy_url=proxy_url,
                    model=model,
                )
                display = (
                    self._t("common.connected_model").format(model=model)
                    if result == f"Connected ({model})"
                    else result
                )
                AppHelper.callAfter(
                    self._finish_asr_test,
                    display,
                    False,
                    generation,
                )
            except Exception as exc:
                AppHelper.callAfter(
                    self._finish_asr_test,
                    f"{type(exc).__name__}: {exc}",
                    True,
                    generation,
                )

        threading.Thread(target=run, daemon=True).start()

    @objc.python_method
    def _finish_asr_test(
        self,
        message: str,
        error: bool,
        generation: int | None = None,
    ) -> None:
        if generation is not None and generation != self.asr_test_generation:
            return
        self.asr_test_button.setEnabled_(True)
        self._set_test_result(self.asr_test_result, message, error=error)

    def testTranslation_(self, _sender) -> None:
        try:
            current = self.store.load()
            translation = self._translation_fields_validated(
                current,
                require_complete=True,
            )
            api_key = self._current_credential_value(
                self.translation_key,
                self.translation_key_revealed,
            ).strip()
            if (
                not api_key
                and self.translation_key_exists[
                    self.active_translation_provider
                ]
                and not self.translation_key_dirty[
                    self.active_translation_provider
                ]
            ):
                api_key = (
                    self.store.translation_key(
                        self.active_translation_provider
                    )
                    or ""
                )
            if not api_key:
                if is_local_url(translation["base_url"]):
                    api_key = "dummy-key-for-local"
                else:
                    raise ValueError(self._t("common.enter_api_key"))
            extra_body = (
                json.loads(translation["extra_body"])
                if translation["extra_body"]
                else None
            )
            thinking = {
                "true": True,
                "false": False,
                "auto": None,
            }[translation["thinking"]]
        except Exception as exc:
            self._set_test_result(
                self.translation_test_result,
                str(exc),
                error=True,
            )
            return

        self.translation_test_generation += 1
        generation = self.translation_test_generation
        self.translation_test_button.setEnabled_(False)
        self._set_test_result(
            self.translation_test_result,
            self._t("common.testing"),
            error=False,
        )

        def run():
            try:
                result = test_translation_connection(
                    base_url=translation["base_url"] or None,
                    api_key=api_key,
                    model=translation["model"],
                    target_lang=translation["target_lang"],
                    extra_body=extra_body,
                    thinking=thinking,
                    proxy_url=translation["proxy_url"],
                )
                AppHelper.callAfter(
                    self._finish_translation_test,
                    result,
                    False,
                    generation,
                )
            except Exception as exc:
                AppHelper.callAfter(
                    self._finish_translation_test,
                    f"{type(exc).__name__}: {exc}",
                    True,
                    generation,
                )

        threading.Thread(target=run, daemon=True).start()

    @objc.python_method
    def _finish_translation_test(
        self,
        message: str,
        error: bool,
        generation: int | None = None,
    ) -> None:
        if (
            generation is not None
            and generation != self.translation_test_generation
        ):
            return
        self.translation_test_button.setEnabled_(
            self.translation_enabled.state() == NSControlStateValueOn
        )
        self._set_test_result(
            self.translation_test_result,
            message,
            error=error,
        )

    @objc.python_method
    def _set_test_result(self, label, message: str, *, error: bool) -> None:
        label.setTextColor_(
            NSColor.systemRedColor()
            if error
            else NSColor.secondaryLabelColor()
        )
        label.setStringValue_(message)

    @objc.python_method
    def _set_status(self, message: str, *, error: bool) -> None:
        self.status_label.setTextColor_(
            NSColor.systemRedColor()
            if error
            else NSColor.secondaryLabelColor()
        )
        self.status_label.setStringValue_(message)

    def windowWillClose_(self, _notification) -> None:
        self.asr_test_generation += 1
        self.translation_test_generation += 1
        self.asr_test_result.setStringValue_("")
        self.translation_test_result.setStringValue_("")
        if self.display_preview_dirty:
            self.display_preview_dirty = False
            self.saved_callback(self.store.load(), False)
        self.asr_key.setStringValue_("")
        self.asr_key_revealed.setStringValue_("")
        self.asr_key_revealed.setHidden_(True)
        self.asr_key.setHidden_(False)
        self.translation_key.setStringValue_("")
        self.translation_key_revealed.setStringValue_("")
        self.translation_key_revealed.setHidden_(True)
        self.translation_key.setHidden_(False)
        self.asr_key_original = None
        self.asr_key_exists = False
        self.asr_key_dirty = False
        self.translation_key_drafts.clear()
        self.translation_key_originals.clear()
        self.translation_key_exists.clear()
        self.translation_key_dirty.clear()
        self.asr_custom_model_draft = ""
        self.translation_base_url_drafts.clear()
        self.translation_model_drafts.clear()
        self.translation_custom_model_drafts.clear()
        self.translation_extra_body_drafts.clear()
