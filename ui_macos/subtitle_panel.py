from pathlib import Path
import time

import objc
from AppKit import (
    NSAnimationContext,
    NSApp,
    NSAppearance,
    NSAppearanceNameDarkAqua,
    NSBackingStoreBuffered,
    NSBezelStyleRounded,
    NSBezierPath,
    NSButton,
    NSColor,
    NSControlSizeSmall,
    NSControlStateValueOff,
    NSControlStateValueOn,
    NSFont,
    NSFontAttributeName,
    NSFontManager,
    NSFontWeightMedium,
    NSFontWeightSemibold,
    NSForegroundColorAttributeName,
    NSImage,
    NSImageLeading,
    NSImageSymbolConfiguration,
    NSImageView,
    NSItalicFontMask,
    NSLayoutAttributeLeading,
    NSLayoutConstraint,
    NSLayoutConstraintOrientationHorizontal,
    NSLayoutPriorityDefaultLow,
    NSLineBreakByTruncatingTail,
    NSLineBreakByWordWrapping,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSModalResponseOK,
    NSPanel,
    NSPasteboard,
    NSPasteboardTypeString,
    NSProgressIndicator,
    NSProgressIndicatorStyleSpinning,
    NSSavePanel,
    NSScreen,
    NSScrollView,
    NSStackView,
    NSStackViewDistributionFill,
    NSStackViewDistributionGravityAreas,
    NSTextField,
    NSTrackingActiveAlways,
    NSTrackingArea,
    NSTrackingInVisibleRect,
    NSTrackingMouseEnteredAndExited,
    NSTrackingMouseMoved,
    NSUserInterfaceLayoutOrientationHorizontal,
    NSUserInterfaceLayoutOrientationVertical,
    NSView,
    NSViewBoundsDidChangeNotification,
    NSViewFrameDidChangeNotification,
    NSViewHeightSizable,
    NSViewWidthSizable,
    NSVisualEffectBlendingModeBehindWindow,
    NSVisualEffectMaterialHUDWindow,
    NSVisualEffectStateActive,
    NSVisualEffectView,
    NSWindowCloseButton,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorStationary,
    NSWindowMiniaturizeButton,
    NSWindowStyleMaskClosable,
    NSWindowStyleMaskFullSizeContentView,
    NSWindowStyleMaskResizable,
    NSWindowStyleMaskTitled,
    NSWindowTitleHidden,
    NSWindowZoomButton,
    NSWorkspace,
    NSFloatingWindowLevel,
    NSNormalWindowLevel,
)
from Foundation import (
    NSMutableAttributedString,
    NSNotificationCenter,
    NSObject,
    NSPointInRect,
    NSURL,
)
from PyObjCTools import AppHelper

from core.application_controller import ApplicationState
from core.export import (
    DISPLAY_MODES,
    SubtitleRecord,
    format_markdown,
    format_plain_text,
    format_srt,
)
from ui_macos.settings_localization import settings_text


CHROME_AUTO_HIDE_DELAY_SECONDS = 5.0
HEADER_VISIBLE_CONTENT_TOP = 42.0
HEADER_HIDDEN_CONTENT_TOP = 10.0
_STANDARD_WINDOW_BUTTONS = (
    NSWindowCloseButton,
    NSWindowMiniaturizeButton,
    NSWindowZoomButton,
)


def _white(alpha: float = 1.0):
    return NSColor.whiteColor().colorWithAlphaComponent_(alpha)


def _rgba(r: float, g: float, b: float, a: float = 1.0):
    return NSColor.colorWithCalibratedRed_green_blue_alpha_(r, g, b, a)


class DraggableView(NSView):
    def mouseDownCanMoveWindow(self):
        return True


class NonDraggableView(NSView):
    def mouseDownCanMoveWindow(self):
        return False


def _install_hover_tracking(view, *, mouse_moved: bool = False) -> None:
    options = (
        NSTrackingMouseEnteredAndExited
        | NSTrackingActiveAlways
        | NSTrackingInVisibleRect
    )
    if mouse_moved:
        options |= NSTrackingMouseMoved
    area = NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
        view.bounds(),
        options,
        view,
        None,
    )
    view.addTrackingArea_(area)


class PanelRootView(NonDraggableView):
    panel = None

    def mouseEntered_(self, _event) -> None:
        if self.panel is not None:
            self.panel.set_pointer_inside(True)

    def mouseMoved_(self, _event) -> None:
        if self.panel is not None:
            self.panel.note_chrome_activity(throttle=True)

    def mouseExited_(self, _event) -> None:
        if self.panel is not None:
            self.panel.set_pointer_inside(False)


class FlippedView(NonDraggableView):
    def isFlipped(self):
        return True


class SubtitleBackgroundView(NonDraggableView):
    opacity = 0.82

    def drawRect_(self, rect) -> None:
        _rgba(0.065, 0.075, 0.095, self.opacity).setFill()
        NSBezierPath.fillRect_(rect)


class HeaderChromeView(NonDraggableView):
    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        _white(0.03).setFill()
        NSBezierPath.fillRect_(bounds)
        _white(0.08).setFill()
        NSBezierPath.fillRect_(NSMakeRect(0.0, 0.0, bounds.size.width, 1.0))


class BannerContainerView(NonDraggableView):
    is_error = False

    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        fill = (
            _rgba(0.86, 0.24, 0.24, 0.22)
            if self.is_error
            else _rgba(0.26, 0.56, 0.96, 0.18)
        )
        stroke = (
            _rgba(0.98, 0.42, 0.42, 0.42)
            if self.is_error
            else _rgba(0.45, 0.72, 1.0, 0.32)
        )
        path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(
                0.5,
                0.5,
                max(0.0, bounds.size.width - 1.0),
                max(0.0, bounds.size.height - 1.0),
            ),
            8.0,
            8.0,
        )
        fill.setFill()
        path.fill()
        stroke.setStroke()
        path.setLineWidth_(1.0)
        path.stroke()


class AudioMeterView(DraggableView):
    audio_level = 0.0

    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        level = max(0.0, min(1.0, float(self.audio_level)))
        scales = (0.58, 1.0, 0.72)
        base_x = 2.0
        for idx, scale in enumerate(scales):
            bar_h = 3.5 + 10.5 * level * scale
            bar_y = (bounds.size.height - bar_h) / 2.0
            bar = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                NSMakeRect(base_x + idx * 5.0, bar_y, 2.5, bar_h),
                1.25,
                1.25,
            )
            bar_alpha = 0.42 + 0.58 * level
            _rgba(0.24, 0.86, 0.58, bar_alpha).setFill()
            bar.fill()


class JumpLatestButtonView(NonDraggableView):
    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        pill = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(
                0.5,
                0.5,
                max(0.0, bounds.size.width - 1.0),
                max(0.0, bounds.size.height - 1.0),
            ),
            bounds.size.height / 2.0,
            bounds.size.height / 2.0,
        )
        _rgba(0.14, 0.17, 0.22, 0.92).setFill()
        pill.fill()
        _white(0.20).setStroke()
        pill.setLineWidth_(1.0)
        pill.stroke()


class ToolbarDividerView(NonDraggableView):
    def drawRect_(self, _rect) -> None:
        bounds = self.bounds()
        _white(0.14).setFill()
        NSBezierPath.fillRect_(
            NSMakeRect(0.0, 5.0, 1.0, max(0.0, bounds.size.height - 10.0))
        )


def _wrapping_label(text: str = ""):
    label = NSTextField.labelWithString_(text)
    label.setSelectable_(True)
    label.setLineBreakMode_(NSLineBreakByWordWrapping)
    label.setUsesSingleLineMode_(False)
    label.setMaximumNumberOfLines_(0)
    label.setContentCompressionResistancePriority_forOrientation_(
        NSLayoutPriorityDefaultLow,
        NSLayoutConstraintOrientationHorizontal,
    )
    return label


def _symbol_image(
    symbol: str,
    description: str,
    tint=None,
    *,
    point_size: float = 13.5,
):
    image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(
        symbol,
        description,
    )
    if image is None:
        return None
    configuration = (
        NSImageSymbolConfiguration.configurationWithPointSize_weight_(
            point_size,
            NSFontWeightMedium,
        )
    )
    if tint is not None:
        configuration = configuration.configurationByApplyingConfiguration_(
            NSImageSymbolConfiguration.configurationWithHierarchicalColor_(
                tint
            )
        )
    image = image.imageWithSymbolConfiguration_(configuration)
    image.setTemplate_(tint is None)
    return image


class HoverToolbarButton(NSButton):
    hovered = False

    def mouseEntered_(self, _event) -> None:
        self.hovered = True
        self.setNeedsDisplay_(True)

    def mouseExited_(self, _event) -> None:
        self.hovered = False
        self.setNeedsDisplay_(True)

    def drawRect_(self, rect) -> None:
        if self.hovered and self.isEnabled():
            box = self.alignmentRectForFrame_(self.bounds())
            pill = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                NSMakeRect(
                    box.origin.x + 0.5,
                    box.origin.y + 0.5,
                    max(0.0, box.size.width - 1.0),
                    max(0.0, box.size.height - 1.0),
                ),
                6.0,
                6.0,
            )
            _white(0.18).setFill()
            pill.fill()
        objc.super(HoverToolbarButton, self).drawRect_(rect)


def _toolbar_button(
    symbol: str,
    description: str,
    target,
    action: str,
    tint=None,
):
    image = _symbol_image(symbol, description, tint)
    button = HoverToolbarButton.buttonWithImage_target_action_(
        image,
        target,
        action,
    )
    button.setBordered_(False)
    button.setContentTintColor_(tint or _white(0.80))
    button.setToolTip_(description)
    button.setAccessibilityLabel_(description)
    _install_hover_tracking(button)
    button.widthAnchor().constraintEqualToConstant_(26).setActive_(True)
    button.heightAnchor().constraintEqualToConstant_(26).setActive_(True)
    return button


class SubtitleToolbarTarget(NSObject):
    def primaryAction_(self, _sender) -> None:
        self.panel.note_chrome_activity()
        if self.panel.toggle_running is not None:
            self.panel.toggle_running()

    def stopAction_(self, _sender) -> None:
        self.panel.note_chrome_activity()
        if self.panel.stop is not None:
            self.panel.stop()

    def cycleDisplayMode_(self, _sender) -> None:
        self.panel.cycle_display_mode()

    def showDisplayModeMenu_(self, sender) -> None:
        self.panel.show_display_mode_menu(sender)

    def selectDisplayMode_(self, sender) -> None:
        mode = sender.representedObject()
        if mode in DISPLAY_MODES:
            self.panel.select_display_mode(mode)

    def showExportMenu_(self, sender) -> None:
        self.panel.show_export_menu(sender)

    def copyAllSubtitles_(self, _sender) -> None:
        self.panel.copy_all_subtitles()

    def exportSRT_(self, _sender) -> None:
        self.panel.export_subtitles("srt")

    def exportMarkdown_(self, _sender) -> None:
        self.panel.export_subtitles("markdown")

    def clearSubtitles_(self, _sender) -> None:
        self.panel.clear(reset_sequence=False)

    def toggleClickThrough_(self, _sender) -> None:
        self.panel.set_click_through(not self.panel.click_through)

    def togglePin_(self, _sender) -> None:
        self.panel.note_chrome_activity()
        pinned = not self.panel.always_on_top
        self.panel.set_always_on_top(pinned)
        if self.panel.pin_changed is not None:
            self.panel.pin_changed(pinned)

    def openSettings_(self, _sender) -> None:
        self.panel.note_chrome_activity()
        if self.panel.open_settings is not None:
            self.panel.open_settings()

    def jumpToLatest_(self, _sender) -> None:
        self.panel.scroll_to_bottom()

    def openBannerAction_(self, _sender) -> None:
        self.panel.open_banner_action()


class SubtitleRow:
    def __init__(
        self,
        chunk_id: int,
        *,
        translation_enabled: bool,
        original_font_size: int,
        translated_font_size: int,
        display_mode: str = "bilingual",
        show_timestamps: bool = True,
        is_latest: bool = True,
    ):
        self.chunk_id = chunk_id
        self.timestamp = time.strftime("%H:%M:%S")
        self.original = ""
        self.translated = ""
        self.begin_ms: int | None = None
        self.end_ms: int | None = None
        self.is_live = False
        self.is_latest = is_latest
        self._live_confirmed = ""
        self._live_interim = ""
        self.translation_enabled = translation_enabled
        self.original_font_size = original_font_size
        self.translated_font_size = translated_font_size
        self.display_mode = display_mode
        self.show_timestamps = show_timestamps

        self.source_label = _wrapping_label()
        self.translation_label = _wrapping_label()
        self.view = NSStackView.stackViewWithViews_(
            [self.source_label, self.translation_label]
        )
        self.view.setOrientation_(
            NSUserInterfaceLayoutOrientationVertical
        )
        self.view.setAlignment_(NSLayoutAttributeLeading)
        self.view.setDistribution_(NSStackViewDistributionFill)
        self.view.setSpacing_(4)
        self.view.setDetachesHiddenViews_(True)
        self.source_label.widthAnchor().constraintEqualToAnchor_(
            self.view.widthAnchor()
        ).setActive_(True)
        self.translation_label.widthAnchor().constraintEqualToAnchor_(
            self.view.widthAnchor()
        ).setActive_(True)
        self.apply_style(
            original_font_size=original_font_size,
            translated_font_size=translated_font_size,
            display_mode=display_mode,
            show_timestamps=show_timestamps,
        )

    def _effective_mode(self) -> str:
        if not self.translation_enabled:
            return "original"
        return self.display_mode

    def set_is_latest(self, is_latest: bool) -> None:
        if self.is_latest == bool(is_latest):
            return
        self.is_latest = bool(is_latest)
        self._render()

    def apply_fonts(
        self,
        original_font_size: int,
        translated_font_size: int,
    ) -> None:
        self.apply_style(
            original_font_size=original_font_size,
            translated_font_size=translated_font_size,
            display_mode=self.display_mode,
            show_timestamps=self.show_timestamps,
        )

    def apply_style(
        self,
        *,
        original_font_size: int,
        translated_font_size: int,
        display_mode: str,
        show_timestamps: bool,
    ) -> None:
        self.original_font_size = original_font_size
        self.translated_font_size = translated_font_size
        self.display_mode = display_mode
        self.show_timestamps = show_timestamps
        mode = self._effective_mode()

        if mode == "original":
            self.source_label.setFont_(
                NSFont.systemFontOfSize_weight_(
                    original_font_size,
                    NSFontWeightMedium,
                )
            )
            self.source_label.setTextColor_(
                _white(1.0 if self.is_latest else 0.82)
            )
        else:
            self.source_label.setFont_(
                NSFont.systemFontOfSize_(original_font_size)
            )
            self.source_label.setTextColor_(_white(0.72))

        self.translation_label.setFont_(
            NSFont.systemFontOfSize_weight_(
                translated_font_size,
                NSFontWeightSemibold,
            )
        )
        self.translation_label.setTextColor_(
            _white(1.0 if self.is_latest else 0.80)
        )
        self._render()

    def set_timing(self, begin_ms: int | None, end_ms: int | None) -> None:
        self.begin_ms = begin_ms
        self.end_ms = end_ms

    def update_final(self, original: str, translated: str) -> None:
        if original:
            self.original = original
            self.is_live = False
            self._live_confirmed = ""
            self._live_interim = ""
        if translated:
            self.translated = translated
        self._render()

    def update_live(self, confirmed: str, interim: str) -> None:
        self.is_live = True
        self._live_confirmed = confirmed
        self._live_interim = interim
        self.original = f"{confirmed}{interim}".strip()
        self._render()

    def to_record(self) -> SubtitleRecord:
        return SubtitleRecord(
            chunk_id=self.chunk_id,
            timestamp=self.timestamp,
            original=self.original,
            translated=self.translated,
            begin_ms=self.begin_ms,
            end_ms=self.end_ms,
        )

    def _timestamp_attributed(self):
        # Fixed subtle monospace timestamp that does not bloat with large fonts.
        ts_font = NSFont.monospacedDigitSystemFontOfSize_weight_(
            10.5,
            NSFontWeightMedium,
        )
        return NSMutableAttributedString.alloc().initWithString_attributes_(
            f"{self.timestamp}  ",
            {
                NSFontAttributeName: ts_font,
                NSForegroundColorAttributeName: _white(0.34),
            },
        )

    def _render(self) -> None:
        mode = self._effective_mode()
        show_source = mode in ("bilingual", "original")
        show_translation = mode in ("bilingual", "translated")

        self.source_label.setHidden_(not show_source)
        if show_source:
            self._render_source(mode)

        self.translation_label.setHidden_(not show_translation)
        if show_translation:
            self._render_translation(mode)

    def _render_source(self, mode: str) -> None:
        base_font = (
            NSFont.systemFontOfSize_weight_(
                self.original_font_size,
                NSFontWeightMedium,
            )
            if mode == "original"
            else NSFont.systemFontOfSize_(self.original_font_size)
        )
        base_color = (
            _white(1.0 if self.is_latest else 0.82)
            if mode == "original"
            else _white(0.72 if self.is_latest else 0.58)
        )

        text = NSMutableAttributedString.alloc().init()
        if self.show_timestamps and (self.original or self._live_interim):
            text.appendAttributedString_(self._timestamp_attributed())

        if self.is_live:
            if self._live_confirmed:
                text.appendAttributedString_(
                    NSMutableAttributedString.alloc().initWithString_attributes_(
                        self._live_confirmed,
                        {
                            NSFontAttributeName: base_font,
                            NSForegroundColorAttributeName: base_color,
                        },
                    )
                )
            if self._live_interim:
                italic_font = (
                    NSFontManager.sharedFontManager().convertFont_toHaveTrait_(
                        base_font,
                        NSItalicFontMask,
                    )
                )
                text.appendAttributedString_(
                    NSMutableAttributedString.alloc().initWithString_attributes_(
                        self._live_interim,
                        {
                            NSFontAttributeName: italic_font,
                            NSForegroundColorAttributeName: _rgba(
                                0.68,
                                0.84,
                                1.0,
                                0.84,
                            ),
                        },
                    )
                )
        else:
            text.appendAttributedString_(
                NSMutableAttributedString.alloc().initWithString_attributes_(
                    self.original,
                    {
                        NSFontAttributeName: base_font,
                        NSForegroundColorAttributeName: base_color,
                    },
                )
            )
        self.source_label.setAttributedStringValue_(text)

    def _render_translation(self, mode: str) -> None:
        translated = self.translated or "…"
        is_failed = translated == "[Translation Failed]"
        font = NSFont.systemFontOfSize_weight_(
            self.translated_font_size,
            NSFontWeightSemibold,
        )
        if is_failed:
            color = _rgba(0.98, 0.45, 0.45, 0.92)
        elif not self.translated:
            color = _white(0.42)
        else:
            color = _white(1.0 if self.is_latest else 0.80)

        if mode == "translated" and self.show_timestamps:
            text = self._timestamp_attributed()
            text.appendAttributedString_(
                NSMutableAttributedString.alloc().initWithString_attributes_(
                    translated,
                    {
                        NSFontAttributeName: font,
                        NSForegroundColorAttributeName: color,
                    },
                )
            )
            self.translation_label.setAttributedStringValue_(text)
        else:
            self.translation_label.setTextColor_(color)
            self.translation_label.setStringValue_(translated)


class SubtitlePanel:
    def __init__(
        self,
        *,
        original_font_size: int = 13,
        translated_font_size: int = 17,
        always_on_top: bool = True,
        background_opacity: float = 0.82,
        translation_enabled: bool = True,
        display_mode: str = "bilingual",
        show_timestamps: bool = True,
        interface_language: str = "en",
        autosave_name: str | None = "MacLiveSubtitlePanel",
    ):
        self.original_font_size = original_font_size
        self.translated_font_size = translated_font_size
        self.always_on_top = always_on_top
        self.background_opacity = background_opacity
        self.translation_enabled = translation_enabled
        self.display_mode = (
            display_mode if display_mode in DISPLAY_MODES else "bilingual"
        )
        self.show_timestamps = show_timestamps
        self.interface_language = interface_language
        self.click_through = False
        self.connecting = False
        self.pointer_inside = False
        self.chrome_auto_hide_delay = CHROME_AUTO_HIDE_DELAY_SECONDS
        self.chrome_hidden = False
        self._chrome_hide_generation = 0
        self._chrome_anim_generation = 0
        self._chrome_animating = False
        self._chrome_scroll_state = None
        self._menu_open = False
        self._last_chrome_activity_at = 0.0
        self.current_state = ApplicationState.IDLE
        self.rows = {}
        self.ordered_ids = []
        self._session_records: dict[int, SubtitleRecord] = {}
        self._session_order: list[int] = []
        self._max_seen_chunk_id = 0
        self._min_chunk_id = 0
        self._trimmed_up_to_id = 0
        self.banner_generation = 0
        self.banner_action_url: str | None = None
        self.toggle_running = None
        self.stop = None
        self.open_settings = None
        self.pin_changed = None
        self.display_mode_changed = None
        self.click_through_changed = None

        style = (
            NSWindowStyleMaskTitled
            | NSWindowStyleMaskClosable
            | NSWindowStyleMaskResizable
            | NSWindowStyleMaskFullSizeContentView
        )
        self.window = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, 740, 260),
            style,
            NSBackingStoreBuffered,
            False,
        )
        self.window.setReleasedWhenClosed_(False)
        self.window.setTitleVisibility_(NSWindowTitleHidden)
        self.window.setTitlebarAppearsTransparent_(True)
        self.window.setMovable_(True)
        self.window.setMovableByWindowBackground_(False)
        self.window.setFloatingPanel_(True)
        self.window.setHidesOnDeactivate_(False)
        self.window.setBecomesKeyOnlyIfNeeded_(False)
        self.window.setAllowsToolTipsWhenApplicationIsInactive_(True)
        self.window.setContentMinSize_((360, 140))
        self.window.setLevel_(
            NSFloatingWindowLevel
            if self.always_on_top
            else NSNormalWindowLevel
        )
        self.window.setOpaque_(False)
        self.window.setBackgroundColor_(
            NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.01)
        )
        self.window.setAppearance_(
            NSAppearance.appearanceNamed_(NSAppearanceNameDarkAqua)
        )
        self.window.setCollectionBehavior_(
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorFullScreenAuxiliary
            | NSWindowCollectionBehaviorStationary
        )
        restored = False
        if autosave_name is not None:
            self.window.setFrameAutosaveName_(autosave_name)
            restored = self.window.setFrameUsingName_(autosave_name)
        if not restored:
            self._set_initial_frame()

        self.content_view = PanelRootView.alloc().initWithFrame_(
            self.window.contentView().bounds()
        )
        self.content_view.panel = self
        _install_hover_tracking(self.content_view, mouse_moved=True)
        self.content_view.setAutoresizingMask_(
            NSViewWidthSizable | NSViewHeightSizable
        )
        self.window.setContentView_(self.content_view)

        # Native HUD blur backing beneath the tinted dark surface.
        self.effect_view = NSVisualEffectView.alloc().initWithFrame_(
            self.content_view.bounds()
        )
        self.effect_view.setMaterial_(NSVisualEffectMaterialHUDWindow)
        self.effect_view.setBlendingMode_(
            NSVisualEffectBlendingModeBehindWindow
        )
        self.effect_view.setState_(NSVisualEffectStateActive)
        self.effect_view.setAutoresizingMask_(
            NSViewWidthSizable | NSViewHeightSizable
        )
        self.content_view.addSubview_(self.effect_view)

        self.background_view = SubtitleBackgroundView.alloc().initWithFrame_(
            self.content_view.bounds()
        )
        self.background_view.setAutoresizingMask_(
            NSViewWidthSizable | NSViewHeightSizable
        )
        self.content_view.addSubview_(self.background_view)
        self.set_background_opacity(self.background_opacity)

        self.header_background = HeaderChromeView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 740, 38)
        )
        self.header_background.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        self.content_view.addSubview_(self.header_background)
        NSLayoutConstraint.activateConstraints_(
            [
                self.header_background.leadingAnchor().constraintEqualToAnchor_(
                    self.content_view.leadingAnchor()
                ),
                self.header_background.trailingAnchor().constraintEqualToAnchor_(
                    self.content_view.trailingAnchor()
                ),
                self.header_background.topAnchor().constraintEqualToAnchor_(
                    self.content_view.topAnchor()
                ),
                self.header_background.heightAnchor().constraintEqualToConstant_(
                    38
                ),
            ]
        )

        self.drag_view = DraggableView.alloc().initWithFrame_(
            self.content_view.bounds()
        )
        self.drag_view.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.content_view.addSubview_(self.drag_view)
        NSLayoutConstraint.activateConstraints_(
            [
                self.drag_view.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.leadingAnchor(),
                    6,
                ),
                self.drag_view.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.trailingAnchor(),
                    -6,
                ),
                self.drag_view.topAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.topAnchor(),
                    6,
                ),
                self.drag_view.heightAnchor().constraintEqualToConstant_(30),
            ]
        )

        # Minimal left header status area (hidden when idle — no "Ready" clutter).
        self.connecting_spinner = NSProgressIndicator.alloc().initWithFrame_(
            NSMakeRect(0, 0, 14, 14)
        )
        self.connecting_spinner.setStyle_(NSProgressIndicatorStyleSpinning)
        self.connecting_spinner.setControlSize_(NSControlSizeSmall)
        self.connecting_spinner.setDisplayedWhenStopped_(False)
        self.connecting_spinner.widthAnchor().constraintEqualToConstant_(
            14
        ).setActive_(True)
        self.connecting_spinner.heightAnchor().constraintEqualToConstant_(
            14
        ).setActive_(True)

        self.audio_meter = AudioMeterView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 18, 18)
        )
        self.audio_meter.widthAnchor().constraintEqualToConstant_(
            18
        ).setActive_(True)
        self.audio_meter.heightAnchor().constraintEqualToConstant_(
            18
        ).setActive_(True)

        self.header_icon = NSImageView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 14, 14)
        )
        self.header_icon.widthAnchor().constraintEqualToConstant_(
            14
        ).setActive_(True)
        self.header_icon.heightAnchor().constraintEqualToConstant_(
            14
        ).setActive_(True)

        self.header_status_label = NSTextField.labelWithString_("")
        self.header_status_label.setFont_(
            NSFont.systemFontOfSize_weight_(11.5, NSFontWeightMedium)
        )
        self.header_status_label.setTextColor_(_white(0.68))
        self.header_status_label.setLineBreakMode_(NSLineBreakByTruncatingTail)
        self.header_status_label.setContentCompressionResistancePriority_forOrientation_(
            NSLayoutPriorityDefaultLow,
            NSLayoutConstraintOrientationHorizontal,
        )

        self.header_status = NSStackView.stackViewWithViews_(
            [
                self.connecting_spinner,
                self.audio_meter,
                self.header_icon,
                self.header_status_label,
            ]
        )
        self.header_status.setOrientation_(
            NSUserInterfaceLayoutOrientationHorizontal
        )
        self.header_status.setSpacing_(6)
        self.header_status.setDetachesHiddenViews_(True)
        self.header_status.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.content_view.addSubview_(self.header_status)

        self.toolbar_target = SubtitleToolbarTarget.alloc().init()
        self.toolbar_target.panel = self
        self.primary_button = _toolbar_button(
            "play.fill",
            self._t("panel.action.start"),
            self.toolbar_target,
            "primaryAction:",
        )
        self.stop_button = _toolbar_button(
            "stop.fill",
            self._t("panel.action.stop"),
            self.toolbar_target,
            "stopAction:",
            _rgba(0.96, 0.36, 0.36, 1.0),
        )
        divider = ToolbarDividerView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 1, 26)
        )
        divider.widthAnchor().constraintEqualToConstant_(1).setActive_(True)
        divider.heightAnchor().constraintEqualToConstant_(26).setActive_(True)

        self.mode_button = _toolbar_button(
            "captions.bubble",
            self._t("panel.action.display_mode"),
            self.toolbar_target,
            "showDisplayModeMenu:",
        )
        self.export_button = _toolbar_button(
            "square.and.arrow.up",
            self._t("panel.action.export"),
            self.toolbar_target,
            "showExportMenu:",
        )
        self.lock_button = _toolbar_button(
            "lock.open",
            self._t("panel.action.lock"),
            self.toolbar_target,
            "toggleClickThrough:",
        )
        self.pin_button = _toolbar_button(
            "pin.fill",
            self._t("panel.action.pin_on"),
            self.toolbar_target,
            "togglePin:",
        )
        self.settings_button = _toolbar_button(
            "gearshape",
            self._t("panel.action.settings"),
            self.toolbar_target,
            "openSettings:",
        )
        self.toolbar = NSStackView.stackViewWithViews_(
            [
                self.primary_button,
                self.stop_button,
                divider,
                self.mode_button,
                self.export_button,
                self.lock_button,
                self.pin_button,
                self.settings_button,
            ]
        )
        self.toolbar.setOrientation_(
            NSUserInterfaceLayoutOrientationHorizontal
        )
        self.toolbar.setSpacing_(3)
        self.toolbar.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.content_view.addSubview_(self.toolbar)
        self.header_trailing_unlocked = (
            self.header_status.trailingAnchor().constraintLessThanOrEqualToAnchor_constant_(
                self.toolbar.leadingAnchor(),
                -8,
            )
        )
        self.header_trailing_locked = (
            self.header_status.trailingAnchor().constraintLessThanOrEqualToAnchor_constant_(
                self.content_view.trailingAnchor(),
                -14,
            )
        )
        NSLayoutConstraint.activateConstraints_(
            [
                self.header_status.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.leadingAnchor(),
                    74,
                ),
                self.header_status.centerYAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.topAnchor(),
                    19,
                ),
                self.header_trailing_unlocked,
                self.toolbar.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.trailingAnchor(),
                    -10,
                ),
                self.toolbar.centerYAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.topAnchor(),
                    19,
                ),
            ]
        )

        # Styled toast banner container with optional System Settings shortcut.
        self.banner_container = BannerContainerView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 680, 32)
        )
        self.banner_container.setHidden_(True)
        self.banner_container.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        self.banner = _wrapping_label()
        self.banner.setFont_(
            NSFont.systemFontOfSize_weight_(12, NSFontWeightMedium)
        )
        self.banner.setAlignment_(0)
        self.banner.setHidden_(True)
        self.banner.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.banner_action_button = NSButton.buttonWithTitle_target_action_(
            self._t("panel.action.open_privacy"),
            self.toolbar_target,
            "openBannerAction:",
        )
        self.banner_action_button.setBezelStyle_(NSBezelStyleRounded)
        self.banner_action_button.setFont_(
            NSFont.systemFontOfSize_weight_(11, NSFontWeightMedium)
        )
        self.banner_action_button.setHidden_(True)
        self.banner_action_button.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        banner_row = NSStackView.stackViewWithViews_(
            [self.banner, self.banner_action_button]
        )
        banner_row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        banner_row.setSpacing_(10)
        banner_row.setDetachesHiddenViews_(True)
        banner_row.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.banner_container.addSubview_(banner_row)
        NSLayoutConstraint.activateConstraints_(
            [
                banner_row.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.banner_container.leadingAnchor(),
                    12,
                ),
                banner_row.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.banner_container.trailingAnchor(),
                    -12,
                ),
                banner_row.topAnchor().constraintEqualToAnchor_constant_(
                    self.banner_container.topAnchor(),
                    7,
                ),
                banner_row.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.banner_container.bottomAnchor(),
                    -7,
                ),
            ]
        )

        self.scroll_view = NSScrollView.alloc().initWithFrame_(
            self.content_view.bounds()
        )
        self.scroll_view.setDrawsBackground_(False)
        self.scroll_view.setHasVerticalScroller_(True)
        self.scroll_view.setAutohidesScrollers_(True)
        self.scroll_view.setAutomaticallyAdjustsContentInsets_(False)

        self.document_view = FlippedView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 680, 200)
        )
        self.document_view.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.rows_stack = NSStackView.alloc().initWithFrame_(
            self.document_view.bounds()
        )
        self.rows_stack.setOrientation_(
            NSUserInterfaceLayoutOrientationVertical
        )
        self.rows_stack.setAlignment_(NSLayoutAttributeLeading)
        self.rows_stack.setDistribution_(
            NSStackViewDistributionGravityAreas
        )
        self.rows_stack.setSpacing_(11)
        self.rows_stack.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.document_view.addSubview_(self.rows_stack)
        self.scroll_view.setDocumentView_(self.document_view)

        NSLayoutConstraint.activateConstraints_(
            [
                self.rows_stack.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.document_view.leadingAnchor(),
                    12,
                ),
                self.rows_stack.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.document_view.trailingAnchor(),
                    -12,
                ),
                self.rows_stack.topAnchor().constraintEqualToAnchor_constant_(
                    self.document_view.topAnchor(),
                    11,
                ),
                self.rows_stack.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.document_view.bottomAnchor(),
                    -11,
                ),
                self.document_view.widthAnchor().constraintEqualToAnchor_(
                    self.scroll_view.contentView().widthAnchor()
                ),
                self.document_view.heightAnchor().constraintGreaterThanOrEqualToAnchor_(
                    self.scroll_view.contentView().heightAnchor()
                ),
            ]
        )

        self.placeholder = _wrapping_label(self._t("panel.placeholder"))
        self.placeholder.setAlignment_(1)
        self.placeholder.setTextColor_(_white(0.46))
        self.placeholder.setFont_(
            NSFont.systemFontOfSize_weight_(13.5, NSFontWeightMedium)
        )
        self.placeholder.setTranslatesAutoresizingMaskIntoConstraints_(False)

        content_stack = NSStackView.stackViewWithViews_(
            [self.banner_container, self.scroll_view]
        )
        self.content_stack = content_stack
        content_stack.setOrientation_(
            NSUserInterfaceLayoutOrientationVertical
        )
        content_stack.setAlignment_(NSLayoutAttributeLeading)
        content_stack.setDistribution_(NSStackViewDistributionFill)
        content_stack.setSpacing_(6)
        content_stack.setDetachesHiddenViews_(True)
        content_stack.setTranslatesAutoresizingMaskIntoConstraints_(False)
        self.content_view.addSubview_(content_stack)
        self.content_view.addSubview_(self.placeholder)
        NSLayoutConstraint.activateConstraints_(
            [
                self.placeholder.centerXAnchor().constraintEqualToAnchor_(
                    self.scroll_view.centerXAnchor()
                ),
                self.placeholder.centerYAnchor().constraintEqualToAnchor_(
                    self.scroll_view.centerYAnchor()
                ),
                self.placeholder.leadingAnchor().constraintGreaterThanOrEqualToAnchor_constant_(
                    self.scroll_view.leadingAnchor(),
                    20,
                ),
                self.placeholder.trailingAnchor().constraintLessThanOrEqualToAnchor_constant_(
                    self.scroll_view.trailingAnchor(),
                    -20,
                ),
            ]
        )
        self.banner_container.widthAnchor().constraintEqualToAnchor_(
            content_stack.widthAnchor()
        ).setActive_(True)
        self.scroll_view.widthAnchor().constraintEqualToAnchor_(
            content_stack.widthAnchor()
        ).setActive_(True)
        self.content_stack_top_constraint = (
            content_stack.topAnchor().constraintEqualToAnchor_constant_(
                self.content_view.topAnchor(),
                HEADER_VISIBLE_CONTENT_TOP,
            )
        )
        NSLayoutConstraint.activateConstraints_(
            [
                content_stack.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.leadingAnchor(),
                    8,
                ),
                content_stack.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.trailingAnchor(),
                    -8,
                ),
                self.content_stack_top_constraint,
                content_stack.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.bottomAnchor(),
                    -10,
                ),
            ]
        )

        # Floating "Jump to latest" pill shown when scrolled up in history.
        self.jump_latest_container = JumpLatestButtonView.alloc().initWithFrame_(
            NSMakeRect(0, 0, 84, 26)
        )
        self.jump_latest_container.setHidden_(True)
        self.jump_latest_container.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        self.jump_latest_button = NSButton.buttonWithTitle_target_action_(
            self._t("panel.action.jump_latest"),
            self.toolbar_target,
            "jumpToLatest:",
        )
        self.jump_latest_button.setBordered_(False)
        self.jump_latest_button.setFont_(
            NSFont.systemFontOfSize_weight_(11.5, NSFontWeightMedium)
        )
        self.jump_latest_button.setContentTintColor_(_white(0.92))
        jump_image = _symbol_image(
            "arrow.down.circle.fill",
            self._t("panel.action.jump_latest"),
            _white(0.92),
            point_size=12.0,
        )
        if jump_image is not None:
            self.jump_latest_button.setImage_(jump_image)
            self.jump_latest_button.setImagePosition_(NSImageLeading)
        self.jump_latest_button.setTranslatesAutoresizingMaskIntoConstraints_(
            False
        )
        self.jump_latest_container.addSubview_(self.jump_latest_button)
        NSLayoutConstraint.activateConstraints_(
            [
                self.jump_latest_button.leadingAnchor().constraintEqualToAnchor_constant_(
                    self.jump_latest_container.leadingAnchor(),
                    10,
                ),
                self.jump_latest_button.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.jump_latest_container.trailingAnchor(),
                    -10,
                ),
                self.jump_latest_button.topAnchor().constraintEqualToAnchor_constant_(
                    self.jump_latest_container.topAnchor(),
                    4,
                ),
                self.jump_latest_button.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.jump_latest_container.bottomAnchor(),
                    -4,
                ),
            ]
        )
        self.content_view.addSubview_(self.jump_latest_container)
        NSLayoutConstraint.activateConstraints_(
            [
                self.jump_latest_container.trailingAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.trailingAnchor(),
                    -16,
                ),
                self.jump_latest_container.bottomAnchor().constraintEqualToAnchor_constant_(
                    self.content_view.bottomAnchor(),
                    -16,
                ),
            ]
        )

        self.layout_pending = False
        self.follow_tail_after_layout = True
        self.history_anchor = None
        self.last_document_height = self.document_view.frame().size.height
        clip_view = self.scroll_view.contentView()
        self.last_viewport_height = clip_view.bounds().size.height
        clip_view.setPostsFrameChangedNotifications_(True)
        clip_view.setPostsBoundsChangedNotifications_(True)
        self.viewport_observer = (
            NSNotificationCenter.defaultCenter()
            .addObserverForName_object_queue_usingBlock_(
                NSViewFrameDidChangeNotification,
                clip_view,
                None,
                self._viewport_frame_changed,
            )
        )
        self.scroll_observer = (
            NSNotificationCenter.defaultCenter()
            .addObserverForName_object_queue_usingBlock_(
                NSViewBoundsDidChangeNotification,
                clip_view,
                None,
                self._viewport_bounds_changed,
            )
        )
        self.refresh_controls(ApplicationState.IDLE)
        self._refresh_mode_button()

    def _t(self, key: str) -> str:
        return settings_text(self.interface_language, key)

    def _placeholder_text(self) -> str:
        if self.current_state is ApplicationState.RUNNING:
            return self._t("panel.placeholder_listening")
        if self.current_state is ApplicationState.PAUSED:
            return self._t("panel.placeholder_paused")
        return self._t("panel.placeholder")

    def _refresh_placeholder(self) -> None:
        self.placeholder.setStringValue_(self._placeholder_text())

    def _window_buttons(self):
        buttons = []
        for kind in _STANDARD_WINDOW_BUTTONS:
            button = self.window.standardWindowButton_(kind)
            if button is not None:
                buttons.append(button)
        return buttons

    def _toolbar_buttons(self):
        return (
            self.primary_button,
            self.stop_button,
            self.mode_button,
            self.export_button,
            self.lock_button,
            self.pin_button,
            self.settings_button,
        )

    def _is_connecting_visible(self) -> bool:
        return self.current_state is ApplicationState.STARTING or (
            self.current_state is ApplicationState.RUNNING and self.connecting
        )

    def _can_auto_hide_chrome(self) -> bool:
        return (
            not self.click_through
            and not self._menu_open
            and not self._is_connecting_visible()
        )

    def _cancel_chrome_auto_hide(self) -> None:
        self._chrome_hide_generation += 1

    def _schedule_chrome_auto_hide(self) -> None:
        self._chrome_hide_generation += 1
        if not self._can_auto_hide_chrome():
            return
        generation = self._chrome_hide_generation
        AppHelper.callLater(
            self.chrome_auto_hide_delay,
            self._auto_hide_chrome,
            generation,
        )

    def _current_window_mouse_location(self):
        return self.window.mouseLocationOutsideOfEventStream()

    def _sync_button_hover_states(self) -> None:
        can_hover = (
            not self.click_through
            and not self.chrome_hidden
            and not self._menu_open
        )
        mouse_loc = self._current_window_mouse_location() if can_hover else None
        for button in self._toolbar_buttons():
            hovered = False
            if (
                mouse_loc is not None
                and button.isEnabled()
                and not button.isHiddenOrHasHiddenAncestor()
            ):
                point = button.convertPoint_fromView_(mouse_loc, None)
                hovered = bool(
                    NSPointInRect(
                        point,
                        button.alignmentRectForFrame_(button.bounds()),
                    )
                )
            if button.hovered != hovered:
                button.hovered = hovered
                button.setNeedsDisplay_(True)

    def _auto_hide_chrome(self, generation: int) -> None:
        if generation != self._chrome_hide_generation:
            return
        if not self._can_auto_hide_chrome():
            return
        if self.chrome_hidden:
            return
        self.chrome_hidden = True
        for button in self._toolbar_buttons():
            if button.hovered:
                button.hovered = False
                button.setNeedsDisplay_(True)
        self._refresh_toolbar_chrome(animate=True)

    def note_chrome_activity(self, *, throttle: bool = False) -> None:
        if self.click_through:
            return
        now = time.monotonic()
        if (
            throttle
            and not self.chrome_hidden
            and (now - self._last_chrome_activity_at) < 0.25
        ):
            return
        self._last_chrome_activity_at = now
        if self.chrome_hidden:
            self.chrome_hidden = False
            self._refresh_toolbar_chrome(animate=True)
            self._sync_button_hover_states()
        self._schedule_chrome_auto_hide()

    def _begin_chrome_scroll_preservation(self, target_top: float) -> None:
        current_top = self.content_stack_top_constraint.constant()
        if current_top == target_top:
            return
        was_near_bottom = self._is_near_bottom()
        clip_origin_y = self.scroll_view.contentView().bounds().origin.y
        self._chrome_scroll_state = (
            was_near_bottom,
            clip_origin_y - current_top,
        )

    def _current_content_top_inset(self) -> float:
        root_h = self.content_view.bounds().size.height
        frame = self.content_stack.frame()
        if root_h <= 0 or frame.size.height <= 0:
            return self.content_stack_top_constraint.constant()
        return max(0.0, root_h - (frame.origin.y + frame.size.height))

    def _refresh_toolbar_chrome(self, *, animate: bool = False) -> None:
        self._chrome_anim_generation += 1
        anim_gen = self._chrome_anim_generation
        window_buttons = self._window_buttons()
        if self.click_through:
            self._chrome_animating = False
            self.toolbar.setHidden_(True)
            self.toolbar.setAlphaValue_(1.0)
            self.header_background.setAlphaValue_(1.0)
            self.header_status.setAlphaValue_(1.0)
            for button in window_buttons:
                button.setHidden_(False)
                button.setAlphaValue_(1.0)
            if (
                self.content_stack_top_constraint.constant()
                != HEADER_VISIBLE_CONTENT_TOP
            ):
                self._begin_chrome_scroll_preservation(
                    HEADER_VISIBLE_CONTENT_TOP
                )
                self.content_stack_top_constraint.setConstant_(
                    HEADER_VISIBLE_CONTENT_TOP
                )
                self.content_view.layoutSubtreeIfNeeded()
                self._content_changed()
            self.header_trailing_unlocked.setActive_(False)
            self.header_trailing_locked.setActive_(True)
            return
        self.header_trailing_locked.setActive_(False)
        self.header_trailing_unlocked.setActive_(True)
        hiding = self.chrome_hidden
        target_alpha = 0.0 if hiding else 1.0
        target_top = (
            HEADER_HIDDEN_CONTENT_TOP
            if hiding
            else HEADER_VISIBLE_CONTENT_TOP
        )
        status_alpha = (
            1.0
            if (not hiding or self._is_connecting_visible())
            else 0.0
        )
        if not hiding:
            self.toolbar.setHidden_(False)
            for button in window_buttons:
                button.setHidden_(False)
        top_changing = (
            self.content_stack_top_constraint.constant() != target_top
        )
        if top_changing:
            self._begin_chrome_scroll_preservation(target_top)
        if animate and bool(self.window.isVisible()):
            self._chrome_animating = True

            def apply_animation(context) -> None:
                context.setDuration_(0.35 if hiding else 0.15)
                context.setAllowsImplicitAnimation_(True)
                self.header_background.animator().setAlphaValue_(target_alpha)
                self.toolbar.animator().setAlphaValue_(target_alpha)
                self.header_status.animator().setAlphaValue_(status_alpha)
                for button in window_buttons:
                    button.animator().setAlphaValue_(target_alpha)
                if top_changing:
                    self.content_stack_top_constraint.animator().setConstant_(
                        target_top
                    )

            def finish_animation() -> None:
                if anim_gen != self._chrome_anim_generation:
                    return
                self._chrome_animating = False
                if self.chrome_hidden and not self.click_through:
                    self.toolbar.setHidden_(True)
                    for button in window_buttons:
                        button.setHidden_(True)
                self._content_changed()

            NSAnimationContext.runAnimationGroup_completionHandler_(
                apply_animation,
                finish_animation,
            )
        else:
            self._chrome_animating = False
            self.header_background.setAlphaValue_(target_alpha)
            self.toolbar.setAlphaValue_(target_alpha)
            self.header_status.setAlphaValue_(status_alpha)
            self.toolbar.setHidden_(hiding)
            for button in window_buttons:
                button.setAlphaValue_(target_alpha)
                button.setHidden_(hiding)
            if top_changing:
                self.content_stack_top_constraint.setConstant_(target_top)
                self.content_view.layoutSubtreeIfNeeded()
                if self._chrome_scroll_state is not None:
                    self._content_changed()

    def _refresh_header_status(self) -> None:
        self.connecting_spinner.stopAnimation_(None)
        self.connecting_spinner.setHidden_(True)
        self.audio_meter.setHidden_(True)
        self.header_icon.setHidden_(True)
        self.header_status_label.setHidden_(True)

        if self.click_through:
            lock_img = _symbol_image(
                "lock.fill",
                self._t("panel.locked_header"),
                _white(0.58),
                point_size=11.0,
            )
            self.header_icon.setImage_(lock_img)
            self.header_icon.setHidden_(False)
            self.header_status_label.setTextColor_(_white(0.58))
            self.header_status_label.setStringValue_(
                self._t("panel.locked_header")
            )
            self.header_status_label.setHidden_(False)
            self.header_status.setHidden_(False)
            return

        if self._is_connecting_visible():
            self.connecting_spinner.setHidden_(False)
            self.connecting_spinner.startAnimation_(None)
            self.header_status_label.setTextColor_(_white(0.66))
            self.header_status_label.setStringValue_(
                self._t("panel.state.connecting")
            )
            self.header_status_label.setHidden_(False)
            self.header_status.setHidden_(False)
            return

        if self.current_state is ApplicationState.RUNNING:
            self.audio_meter.setHidden_(False)
            self.header_status.setHidden_(False)
            return

        if self.current_state is ApplicationState.PAUSED:
            pause_img = _symbol_image(
                "pause.circle.fill",
                self._t("panel.state.paused"),
                _rgba(0.98, 0.74, 0.22, 0.95),
                point_size=12.0,
            )
            self.header_icon.setImage_(pause_img)
            self.header_icon.setHidden_(False)
            self.header_status_label.setTextColor_(
                _rgba(0.98, 0.80, 0.36, 0.92)
            )
            self.header_status_label.setStringValue_(
                self._t("panel.state.paused")
            )
            self.header_status_label.setHidden_(False)
            self.header_status.setHidden_(False)
            return

        # Idle, stopping, or failed (errors appear in banner): keep header clean.
        self.header_status.setHidden_(True)

    def set_pointer_inside(self, inside: bool) -> None:
        self.pointer_inside = bool(inside)
        if self.pointer_inside:
            self.note_chrome_activity()
        elif not self.click_through and not self.chrome_hidden:
            self._schedule_chrome_auto_hide()

    def set_connecting(self, connecting: bool) -> None:
        self.connecting = bool(connecting)
        self._refresh_header_status()
        if self._is_connecting_visible():
            self._cancel_chrome_auto_hide()
            if self.chrome_hidden:
                self.chrome_hidden = False
                self._refresh_toolbar_chrome(animate=True)
                self._sync_button_hover_states()
        elif not self.click_through and not self.chrome_hidden:
            self._schedule_chrome_auto_hide()

    def set_interface_language(self, language: str) -> None:
        self.interface_language = language
        self._refresh_placeholder()
        self.jump_latest_button.setTitle_(self._t("panel.action.jump_latest"))
        self.banner_action_button.setTitle_(
            self._t("panel.action.open_privacy")
        )
        self._set_button_symbol(
            self.stop_button,
            "stop.fill",
            self._t("panel.action.stop"),
            _rgba(0.96, 0.36, 0.36, 1.0),
        )
        self._set_button_symbol(
            self.export_button,
            "square.and.arrow.up",
            self._t("panel.action.export"),
        )
        self._refresh_lock_button()
        self._set_button_symbol(
            self.settings_button,
            "gearshape",
            self._t("panel.action.settings"),
        )
        self.refresh_controls(self.current_state)
        self._refresh_mode_button()

    def configure_controls(
        self,
        *,
        toggle_running,
        stop,
        open_settings,
        pin_changed,
        display_mode_changed=None,
        click_through_changed=None,
    ):
        self.toggle_running = toggle_running
        self.stop = stop
        self.open_settings = open_settings
        self.pin_changed = pin_changed
        self.display_mode_changed = display_mode_changed
        self.click_through_changed = click_through_changed
        return self

    def refresh_controls(self, state: ApplicationState) -> None:
        was_connecting_visible = self._is_connecting_visible()
        self.current_state = state
        if state is ApplicationState.RUNNING:
            symbol = "pause.fill"
            description = self._t("panel.action.pause")
            primary_tint = _rgba(0.28, 0.86, 0.60, 1.0)
        elif state is ApplicationState.PAUSED:
            symbol = "play.fill"
            description = self._t("panel.action.resume")
            primary_tint = _rgba(0.98, 0.76, 0.24, 1.0)
        else:
            symbol = "play.fill"
            description = self._t("panel.action.start")
            primary_tint = None
        self._set_button_symbol(
            self.primary_button,
            symbol,
            description,
            primary_tint,
        )
        self.primary_button.setEnabled_(
            state
            not in {
                ApplicationState.STARTING,
                ApplicationState.STOPPING,
            }
        )
        self.stop_button.setEnabled_(
            state in {ApplicationState.RUNNING, ApplicationState.PAUSED}
        )
        self._refresh_pin_button()
        if state is not ApplicationState.RUNNING:
            self.audio_meter.audio_level = 0.0
            self.audio_meter.setNeedsDisplay_(True)
        self._refresh_placeholder()
        self._refresh_header_status()
        if self._is_connecting_visible():
            self._cancel_chrome_auto_hide()
            if self.chrome_hidden:
                self.chrome_hidden = False
                self._refresh_toolbar_chrome(animate=True)
                self._sync_button_hover_states()
            else:
                self._refresh_toolbar_chrome()
        else:
            self._refresh_toolbar_chrome()
            if (was_connecting_visible or self.window.isVisible()) and not self.chrome_hidden:
                self._schedule_chrome_auto_hide()

    def set_audio_level(self, level: float) -> None:
        clamped = max(0.0, min(1.0, float(level)))
        if abs(clamped - self.audio_meter.audio_level) < 0.02:
            return
        self.audio_meter.audio_level = clamped
        self.audio_meter.setNeedsDisplay_(True)

    def set_always_on_top(self, enabled: bool) -> None:
        self.always_on_top = enabled
        self.window.setLevel_(
            NSFloatingWindowLevel if enabled else NSNormalWindowLevel
        )
        self._refresh_pin_button()

    def set_background_opacity(self, opacity: float) -> None:
        self.background_opacity = opacity
        self.background_view.opacity = opacity
        self.background_view.setNeedsDisplay_(True)

    def _refresh_lock_button(self) -> None:
        key = "panel.action.unlock" if self.click_through else "panel.action.lock"
        self._set_button_symbol(
            self.lock_button,
            "lock.fill" if self.click_through else "lock.open",
            self._t(key),
            NSColor.controlAccentColor() if self.click_through else None,
        )

    def set_click_through(self, enabled: bool) -> None:
        locked = bool(enabled)
        if locked == self.click_through:
            return
        self.click_through = locked
        if locked and self.ordered_ids:
            self.scroll_to_bottom()
        self.window.setIgnoresMouseEvents_(locked)
        if locked:
            self._cancel_chrome_auto_hide()
            self.chrome_hidden = False
            self.jump_latest_container.setHidden_(True)
            if self.window.isKeyWindow():
                NSApp.deactivate()
        self._refresh_lock_button()
        self._refresh_header_status()
        self._refresh_toolbar_chrome()
        if not locked:
            self._update_jump_latest_visibility()
            self.note_chrome_activity()
        if self.click_through_changed is not None:
            self.click_through_changed(self.click_through)

    def select_display_mode(self, mode: str) -> None:
        if mode not in DISPLAY_MODES or not self.translation_enabled:
            return
        self.set_display_mode(mode)
        if self.display_mode_changed is not None:
            self.display_mode_changed(mode)

    def cycle_display_mode(self) -> None:
        if not self.translation_enabled:
            return
        index = DISPLAY_MODES.index(self.display_mode)
        next_mode = DISPLAY_MODES[(index + 1) % len(DISPLAY_MODES)]
        self.select_display_mode(next_mode)

    def show_display_mode_menu(self, sender) -> None:
        if not self.translation_enabled:
            return
        menu = NSMenu.alloc().initWithTitle_("")
        menu.setAutoenablesItems_(False)
        for mode in DISPLAY_MODES:
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                self._t(f"display_mode.{mode}"),
                "selectDisplayMode:",
                "",
            )
            item.setTarget_(self.toolbar_target)
            item.setRepresentedObject_(mode)
            item.setState_(
                NSControlStateValueOn
                if mode == self.display_mode
                else NSControlStateValueOff
            )
            menu.addItem_(item)
        bounds = sender.bounds()
        self._menu_open = True
        self._cancel_chrome_auto_hide()
        try:
            menu.popUpMenuPositioningItem_atLocation_inView_(
                None,
                (0.0, bounds.size.height + 4.0),
                sender,
            )
        finally:
            self._menu_open = False
            self.note_chrome_activity()
            self._sync_button_hover_states()

    def set_display_mode(self, mode: str) -> None:
        if mode not in DISPLAY_MODES:
            mode = "bilingual"
        self.display_mode = mode
        self._refresh_mode_button()
        for row in self.rows.values():
            row.apply_style(
                original_font_size=self.original_font_size,
                translated_font_size=self.translated_font_size,
                display_mode=self.display_mode,
                show_timestamps=self.show_timestamps,
            )
        self._content_changed()

    def _refresh_mode_button(self) -> None:
        self.mode_button.setEnabled_(self.translation_enabled)
        if not self.translation_enabled:
            self._set_button_symbol(
                self.mode_button,
                "text.alignleft",
                self._t("panel.action.display_mode_disabled"),
                None,
            )
            return
        symbol = {
            "bilingual": "captions.bubble",
            "translated": "character.bubble",
            "original": "text.alignleft",
        }[self.display_mode]
        tint = (
            NSColor.controlAccentColor()
            if self.display_mode != "bilingual"
            else None
        )
        mode_name = self._t(f"display_mode.{self.display_mode}")
        sep = "：" if self.interface_language == "zh" else ": "
        tooltip = f"{self._t('panel.action.display_mode')}{sep}{mode_name}"
        self._set_button_symbol(self.mode_button, symbol, tooltip, tint)

    def _refresh_pin_button(self) -> None:
        symbol = "pin.fill" if self.always_on_top else "pin"
        description = self._t(
            "panel.action.pin_on"
            if self.always_on_top
            else "panel.action.pin_off"
        )
        self._set_button_symbol(
            self.pin_button,
            symbol,
            description,
            NSColor.controlAccentColor() if self.always_on_top else None,
        )

    def _set_button_symbol(
        self,
        button,
        symbol: str,
        description: str,
        tint=None,
    ) -> None:
        image = _symbol_image(symbol, description, tint)
        if image is not None:
            button.setImage_(image)
        button.setContentTintColor_(tint or _white(0.80))
        button.setToolTip_(description)
        button.setAccessibilityLabel_(description)

    def _record_session_row(self, row: SubtitleRow) -> None:
        cid = row.chunk_id
        if cid not in self._session_records:
            insert_idx = len(self._session_order)
            for idx, existing_id in enumerate(self._session_order):
                if existing_id > cid:
                    insert_idx = idx
                    break
            self._session_order.insert(insert_idx, cid)
        self._session_records[cid] = row.to_record()

    def records(self) -> list[SubtitleRecord]:
        return [self._session_records[cid] for cid in self._session_order]

    def show_export_menu(self, sender) -> None:
        menu = NSMenu.alloc().initWithTitle_("")
        menu.setAutoenablesItems_(False)
        has_rows = bool(self._session_order)
        for title_key, action, enabled in (
            ("panel.export.copy_all", "copyAllSubtitles:", has_rows),
            ("panel.export.srt", "exportSRT:", has_rows),
            ("panel.export.markdown", "exportMarkdown:", has_rows),
        ):
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                self._t(title_key),
                action,
                "",
            )
            item.setTarget_(self.toolbar_target)
            item.setEnabled_(enabled)
            menu.addItem_(item)
        menu.addItem_(NSMenuItem.separatorItem())
        clear_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
            self._t("panel.export.clear"),
            "clearSubtitles:",
            "",
        )
        clear_item.setTarget_(self.toolbar_target)
        clear_item.setEnabled_(has_rows)
        menu.addItem_(clear_item)

        bounds = sender.bounds()
        self._menu_open = True
        self._cancel_chrome_auto_hide()
        try:
            menu.popUpMenuPositioningItem_atLocation_inView_(
                None,
                (0.0, bounds.size.height + 4.0),
                sender,
            )
        finally:
            self._menu_open = False
            self.note_chrome_activity()
            self._sync_button_hover_states()

    def copy_all_subtitles(self) -> None:
        text = format_plain_text(
            self.records(),
            mode=self.display_mode if self.translation_enabled else "original",
            include_timestamps=self.show_timestamps,
        )
        if not text:
            self.show_status(self._t("panel.export.empty"), timeout_ms=2000)
            return
        pasteboard = NSPasteboard.generalPasteboard()
        pasteboard.clearContents()
        pasteboard.setString_forType_(text, NSPasteboardTypeString)
        self.show_status(self._t("panel.export.copied"), timeout_ms=1800)

    def export_subtitles(self, fmt: str) -> None:
        records = self.records()
        effective_mode = (
            self.display_mode if self.translation_enabled else "original"
        )
        if fmt == "srt":
            content = format_srt(records, mode=effective_mode)
            ext = "srt"
        else:
            content = format_markdown(records, mode=effective_mode)
            ext = "md"
        if not content:
            self.show_status(self._t("panel.export.empty"), timeout_ms=2000)
            return

        save_panel = NSSavePanel.savePanel()
        save_panel.setCanCreateDirectories_(True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        save_panel.setNameFieldStringValue_(f"subtitles-{stamp}.{ext}")
        if save_panel.runModal() == NSModalResponseOK:
            url = save_panel.URL()
            if url is not None:
                destination = Path(str(url.path()))
                destination.write_text(content, encoding="utf-8")
                self.show_status(
                    f"{self._t('panel.export.saved')} {destination.name}",
                    timeout_ms=2500,
                )

    def _set_initial_frame(self) -> None:
        screen = NSScreen.mainScreen()
        if screen is None:
            return
        visible = screen.visibleFrame()
        width = min(740, visible.size.width * 0.7)
        height = min(260, visible.size.height * 0.3)
        x = visible.origin.x + (visible.size.width - width) / 2
        y = visible.origin.y + 60
        self.window.setFrame_display_(
            NSMakeRect(x, y, width, height),
            False,
        )

    def show(self) -> None:
        self.window.orderFrontRegardless()
        self.note_chrome_activity()

    def close(self) -> None:
        self._cancel_chrome_auto_hide()
        center = NSNotificationCenter.defaultCenter()
        center.removeObserver_(self.viewport_observer)
        center.removeObserver_(self.scroll_observer)
        self.window.close()

    def is_visible(self) -> bool:
        return bool(self.window.isVisible())

    def set_translation_enabled(self, enabled: bool) -> None:
        self.translation_enabled = enabled
        self._refresh_mode_button()
        for row in self.rows.values():
            row.translation_enabled = enabled
            row.apply_style(
                original_font_size=self.original_font_size,
                translated_font_size=self.translated_font_size,
                display_mode=self.display_mode,
                show_timestamps=self.show_timestamps,
            )
        self._content_changed()

    def apply_display_preferences(
        self,
        *,
        original_font_size: int,
        translated_font_size: int,
        always_on_top: bool,
        background_opacity: float,
        display_mode: str | None = None,
        show_timestamps: bool | None = None,
    ) -> None:
        self.original_font_size = original_font_size
        self.translated_font_size = translated_font_size
        if display_mode is not None and display_mode in DISPLAY_MODES:
            self.display_mode = display_mode
            self._refresh_mode_button()
        if show_timestamps is not None:
            self.show_timestamps = bool(show_timestamps)
        self.set_always_on_top(always_on_top)
        self.set_background_opacity(background_opacity)
        for row in self.rows.values():
            row.apply_style(
                original_font_size=original_font_size,
                translated_font_size=translated_font_size,
                display_mode=self.display_mode,
                show_timestamps=self.show_timestamps,
            )
        self._content_changed()

    def set_sentence_timing(
        self,
        chunk_id: int,
        begin_ms: int | None,
        end_ms: int | None,
    ) -> None:
        if chunk_id < self._min_chunk_id:
            return
        self._max_seen_chunk_id = max(self._max_seen_chunk_id, chunk_id)
        if chunk_id not in self.rows and chunk_id <= self._trimmed_up_to_id:
            existing = self._session_records.get(chunk_id)
            if existing is not None:
                self._session_records[chunk_id] = SubtitleRecord(
                    chunk_id=existing.chunk_id,
                    timestamp=existing.timestamp,
                    original=existing.original,
                    translated=existing.translated,
                    begin_ms=begin_ms if begin_ms is not None else existing.begin_ms,
                    end_ms=end_ms if end_ms is not None else existing.end_ms,
                )
            return
        row = self._row(chunk_id)
        row.set_timing(begin_ms, end_ms)
        self._record_session_row(row)

    def update_text(
        self,
        chunk_id: int,
        original_text: str,
        translated_text: str,
    ) -> None:
        if chunk_id < self._min_chunk_id:
            return
        self._max_seen_chunk_id = max(self._max_seen_chunk_id, chunk_id)
        if chunk_id not in self.rows and chunk_id <= self._trimmed_up_to_id:
            existing = self._session_records.get(chunk_id)
            if existing is not None:
                self._session_records[chunk_id] = SubtitleRecord(
                    chunk_id=existing.chunk_id,
                    timestamp=existing.timestamp,
                    original=(
                        original_text
                        if original_text
                        else existing.original
                    ),
                    translated=(
                        translated_text
                        if translated_text
                        else existing.translated
                    ),
                    begin_ms=existing.begin_ms,
                    end_ms=existing.end_ms,
                )
            return
        row = self._row(chunk_id)
        row.update_final(original_text, translated_text)
        self._record_session_row(row)
        self._content_changed()

    def update_live_text(
        self,
        chunk_id: int,
        confirmed_text: str,
        interim_text: str,
    ) -> None:
        if chunk_id < self._min_chunk_id:
            return
        self._max_seen_chunk_id = max(self._max_seen_chunk_id, chunk_id)
        if chunk_id not in self.rows and chunk_id <= self._trimmed_up_to_id:
            return
        row = self._row(chunk_id)
        row.update_live(confirmed_text or "", interim_text or "")
        self._record_session_row(row)
        self._content_changed()

    def _row_rect_in_document(self, row: SubtitleRow):
        return self.document_view.convertRect_fromView_(
            row.view.bounds(),
            row.view,
        )

    def _capture_history_anchor(self, removed_id: int) -> None:
        if self._is_near_bottom():
            self.history_anchor = None
            return
        if (
            self.history_anchor is not None
            and self.history_anchor[0] != removed_id
        ):
            return

        self.history_anchor = None
        viewport_top = self.scroll_view.contentView().bounds().origin.y
        for chunk_id in self.ordered_ids:
            if chunk_id == removed_id:
                continue
            row = self.rows[chunk_id]
            rect = self._row_rect_in_document(row)
            if rect.origin.y + rect.size.height >= viewport_top:
                self.history_anchor = (
                    chunk_id,
                    rect.origin.y - viewport_top,
                )
                return

    def _refresh_latest_emphasis(self) -> None:
        latest_id = self.ordered_ids[-1] if self.ordered_ids else None
        for cid, row in self.rows.items():
            row.set_is_latest(cid == latest_id)

    def _row(self, chunk_id: int) -> SubtitleRow:
        existing = self.rows.get(chunk_id)
        if existing is not None:
            return existing
        if not self.placeholder.isHidden():
            self.placeholder.setHidden_(True)

        row = SubtitleRow(
            chunk_id,
            translation_enabled=self.translation_enabled,
            original_font_size=self.original_font_size,
            translated_font_size=self.translated_font_size,
            display_mode=self.display_mode,
            show_timestamps=self.show_timestamps,
            is_latest=True,
        )
        insert_index = len(self.ordered_ids)
        for index, existing_id in enumerate(self.ordered_ids):
            if existing_id > chunk_id:
                insert_index = index
                break
        self.ordered_ids.insert(insert_index, chunk_id)
        self.rows[chunk_id] = row
        self.rows_stack.insertArrangedSubview_atIndex_(
            row.view,
            insert_index,
        )
        row.view.widthAnchor().constraintEqualToAnchor_(
            self.rows_stack.widthAnchor()
        ).setActive_(True)

        if len(self.ordered_ids) > 200:
            oldest_id = self.ordered_ids[0]
            self._trimmed_up_to_id = max(self._trimmed_up_to_id, oldest_id)
            self._capture_history_anchor(oldest_id)
            self.ordered_ids.pop(0)
            oldest = self.rows.pop(oldest_id)
            self.rows_stack.removeArrangedSubview_(oldest.view)
            oldest.view.removeFromSuperview()
        self._refresh_latest_emphasis()
        return row

    def clear(self, *, reset_sequence: bool = True) -> None:
        if reset_sequence:
            self._min_chunk_id = 0
            self._max_seen_chunk_id = 0
        else:
            self._min_chunk_id = self._max_seen_chunk_id + 1
        self._trimmed_up_to_id = 0
        self.history_anchor = None
        self._chrome_scroll_state = None
        for row in self.rows.values():
            self.rows_stack.removeArrangedSubview_(row.view)
            row.view.removeFromSuperview()
        self.rows.clear()
        self.ordered_ids.clear()
        self._session_records.clear()
        self._session_order.clear()
        self._refresh_placeholder()
        self.placeholder.setHidden_(False)
        self.jump_latest_container.setHidden_(True)
        self._content_changed()

    def show_error(
        self,
        message: str,
        *,
        timeout_ms: int = 8000,
        action_url: str | None = None,
    ) -> None:
        self.banner_container.is_error = True
        self.banner.setTextColor_(_rgba(1.0, 0.56, 0.54, 1.0))
        self._show_banner(message, timeout_ms, action_url=action_url)

    def show_status(self, message: str, *, timeout_ms: int = 2000) -> None:
        self.banner_container.is_error = False
        self.banner.setTextColor_(_rgba(0.68, 0.86, 1.0, 1.0))
        self._show_banner(message, timeout_ms, action_url=None)

    def open_banner_action(self) -> None:
        if self.banner_action_url:
            NSWorkspace.sharedWorkspace().openURL_(
                NSURL.URLWithString_(self.banner_action_url)
            )

    def _show_banner(
        self,
        message: str,
        timeout_ms: int,
        *,
        action_url: str | None = None,
    ) -> None:
        self.banner_generation += 1
        generation = self.banner_generation
        normalized = message.strip()
        if not normalized:
            self.banner.setHidden_(True)
            self.banner_action_button.setHidden_(True)
            self.banner_container.setHidden_(True)
            self.banner_action_url = None
            return
        self.banner_action_url = action_url
        self.banner.setStringValue_(normalized)
        self.banner.setHidden_(False)
        self.banner_action_button.setHidden_(action_url is None)
        self.banner_container.setHidden_(False)
        self.banner_container.setNeedsDisplay_(True)
        if timeout_ms > 0:
            AppHelper.callLater(
                timeout_ms / 1000,
                self._hide_banner,
                generation,
            )

    def _hide_banner(self, generation: int) -> None:
        if generation == self.banner_generation:
            self.banner.setHidden_(True)
            self.banner_action_button.setHidden_(True)
            self.banner_container.setHidden_(True)
            self.banner_action_url = None

    def scroll_to_bottom(self) -> None:
        self._chrome_scroll_state = None
        self.window.contentView().layoutSubtreeIfNeeded()
        clip = self.scroll_view.contentView()
        viewport_height = clip.bounds().size.height
        document_height = self.document_view.frame().size.height
        bottom = max(0, document_height - viewport_height)
        clip.scrollToPoint_((0, bottom))
        self.scroll_view.reflectScrolledClipView_(clip)
        self.last_document_height = document_height
        self.last_viewport_height = viewport_height
        self._update_jump_latest_visibility()

    def _viewport_frame_changed(self, _notification) -> None:
        self._content_changed()

    def _viewport_bounds_changed(self, _notification) -> None:
        self._update_jump_latest_visibility()

    def _update_jump_latest_visibility(self) -> None:
        if self.click_through or not self.ordered_ids:
            self.jump_latest_container.setHidden_(True)
            return
        clip = self.scroll_view.contentView()
        document_height = self.document_view.frame().size.height
        viewport_height = clip.bounds().size.height
        bottom = max(0.0, document_height - viewport_height)
        scrolled_up = bottom > 24.0 and clip.bounds().origin.y < bottom - 40.0
        self.jump_latest_container.setHidden_(not scrolled_up)

    def _content_changed(self) -> None:
        if self.layout_pending:
            return
        self.follow_tail_after_layout = self._is_near_bottom()
        self.layout_pending = True
        AppHelper.callAfter(self._layout_content)

    def _is_near_bottom(self) -> bool:
        clip = self.scroll_view.contentView()
        bottom = max(
            0,
            self.last_document_height - self.last_viewport_height,
        )
        return clip.bounds().origin.y >= max(0, bottom - 24)

    def _layout_content(self) -> None:
        try:
            chrome_scroll = self._chrome_scroll_state
            near_bottom = self._is_near_bottom()
            follow_tail = (
                chrome_scroll[0]
                if chrome_scroll is not None
                else (self.follow_tail_after_layout and near_bottom)
            )
            self.window.contentView().layoutSubtreeIfNeeded()
            clip = self.scroll_view.contentView()
            viewport_height = clip.bounds().size.height
            document_height = self.document_view.frame().size.height
            bottom = max(0, document_height - viewport_height)
            if follow_tail:
                clip.scrollToPoint_((0, bottom))
            elif chrome_scroll is not None:
                _was_near, anchor_offset = chrome_scroll
                target_y = min(
                    bottom,
                    max(0.0, anchor_offset + self._current_content_top_inset()),
                )
                clip.scrollToPoint_((0, target_y))
            elif self.history_anchor is not None and not near_bottom:
                chunk_id, viewport_offset = self.history_anchor
                row = self.rows.get(chunk_id)
                if row is not None:
                    anchor_y = self._row_rect_in_document(row).origin.y
                    target_y = min(
                        bottom,
                        max(0, anchor_y - viewport_offset),
                    )
                    clip.scrollToPoint_((0, target_y))
            self.scroll_view.reflectScrolledClipView_(clip)
            self.last_document_height = document_height
            self.last_viewport_height = viewport_height
            self._update_jump_latest_visibility()
        finally:
            self.history_anchor = None
            if not self._chrome_animating:
                self._chrome_scroll_state = None
            self.layout_pending = False
