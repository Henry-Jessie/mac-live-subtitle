import unittest
from unittest.mock import patch

from AppKit import (
    NSApplication,
    NSMakeRect,
    NSNormalWindowLevel,
    NSWindowStyleMaskNonactivatingPanel,
    NSWindowStyleMaskResizable,
)

from core.application_controller import ApplicationState
from ui_macos.subtitle_panel import SubtitlePanel


class SubtitlePanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = NSApplication.sharedApplication()

    def setUp(self):
        self.panel = SubtitlePanel(autosave_name=None)

    def tearDown(self):
        self.panel.close()

    def test_rows_are_ordered_and_capped(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(2, "second", "")
            self.panel.update_text(1, "first", "")
            for chunk_id in range(3, 202):
                self.panel.update_text(chunk_id, str(chunk_id), "")

        self.assertEqual(len(self.panel.ordered_ids), 200)
        self.assertEqual(self.panel.ordered_ids[0], 2)
        self.assertEqual(self.panel.ordered_ids[-1], 201)
        self.assertNotIn(1, self.panel.rows)

    def test_interim_and_final_update_one_row(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_live_text(7, "", "growing")
            self.panel.update_text(7, "finished", "translated")

        self.assertEqual(self.panel.ordered_ids, [7])
        row = self.panel.rows[7]
        self.assertEqual(row.original, "finished")
        self.assertEqual(row.translated, "translated")

    def test_content_updates_grow_document_and_scroll_to_bottom(self):
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            for chunk_id in range(20):
                self.panel.update_text(
                    chunk_id,
                    "source text " * 12,
                    "translated text " * 8,
                )

        clip = self.panel.scroll_view.contentView()
        bottom = max(
            0,
            self.panel.document_view.frame().size.height
            - clip.bounds().size.height,
        )
        self.assertGreater(bottom, 0)
        self.assertAlmostEqual(clip.bounds().origin.y, bottom)

    def test_manual_scroll_position_survives_live_updates(self):
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            for chunk_id in range(20):
                self.panel.update_text(
                    chunk_id,
                    "source text " * 12,
                    "translated text " * 8,
                )

        clip = self.panel.scroll_view.contentView()
        clip.scrollToPoint_((0, 0))
        self.panel.scroll_view.reflectScrolledClipView_(clip)

        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            self.panel.update_live_text(
                19,
                "confirmed ",
                "interim text " * 30,
            )

        self.assertEqual(clip.bounds().origin.y, 0)

    def test_content_updates_coalesce_pending_layout(self):
        callbacks = []
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callbacks.append(
                (callback, args)
            ),
        ):
            for index in range(100):
                self.panel.update_live_text(
                    1,
                    "",
                    f"interim {index}",
                )

            self.assertEqual(len(callbacks), 1)
            callback, args = callbacks[0]
            callback(*args)

        self.assertFalse(self.panel.layout_pending)

    def test_history_trim_preserves_visible_row_anchor(self):
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            for chunk_id in range(200):
                self.panel.update_text(
                    chunk_id,
                    "source text " * 12,
                    "translated text " * 8,
                )

        clip = self.panel.scroll_view.contentView()
        target = self.panel.rows[100]
        target_y = self.panel._row_rect_in_document(target).origin.y
        clip.scrollToPoint_((0, target_y))
        self.panel.scroll_view.reflectScrolledClipView_(clip)
        before = (
            self.panel._row_rect_in_document(target).origin.y
            - clip.bounds().origin.y
        )

        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            self.panel.update_text(
                200,
                "source text " * 12,
                "translated text " * 8,
            )

        after = (
            self.panel._row_rect_in_document(target).origin.y
            - clip.bounds().origin.y
        )
        self.assertEqual(self.panel.ordered_ids[0], 1)
        self.assertAlmostEqual(after, before)

    def test_viewport_height_changes_respect_tail_following(self):
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            for chunk_id in range(20):
                self.panel.update_text(
                    chunk_id,
                    "source text " * 12,
                    "translated text " * 8,
                )

        clip = self.panel.scroll_view.contentView()
        frame = self.panel.window.frame()
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            self.panel.window.setFrame_display_(
                NSMakeRect(
                    frame.origin.x,
                    frame.origin.y,
                    frame.size.width,
                    180,
                ),
                False,
            )
            self.panel._viewport_frame_changed(None)

        bottom = max(
            0,
            self.panel.document_view.frame().size.height
            - clip.bounds().size.height,
        )
        self.assertAlmostEqual(clip.bounds().origin.y, bottom)

        clip.scrollToPoint_((0, 0))
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            self.panel.window.setFrame_display_(frame, False)
            self.panel._viewport_frame_changed(None)

        self.assertEqual(clip.bounds().origin.y, 0)

    def test_long_subtitles_wrap_without_expanding_panel_content(self):
        initial_width = self.panel.window.frame().size.width
        with patch(
            "ui_macos.subtitle_panel.AppHelper.callAfter",
            side_effect=lambda callback, *args: callback(*args),
        ):
            self.panel.update_text(
                1,
                "This is a long subtitle without manual line breaks. " * 40,
                "这是一段没有手动换行的长字幕。" * 80,
            )

        self.panel.window.contentView().layoutSubtreeIfNeeded()
        row = self.panel.rows[1]
        clip_width = self.panel.scroll_view.contentView().bounds().size.width

        self.assertAlmostEqual(
            self.panel.window.frame().size.width,
            initial_width,
        )
        self.assertLessEqual(
            self.panel.content_view.frame().size.width,
            initial_width,
        )
        self.assertLessEqual(clip_width, initial_width)
        self.assertLessEqual(
            row.source_label.frame().size.width,
            clip_width,
        )
        self.assertLessEqual(
            row.translation_label.frame().size.width,
            clip_width,
        )
        self.assertGreater(
            row.source_label.frame().size.height,
            self.panel.original_font_size * 2,
        )
        self.assertGreater(
            row.translation_label.frame().size.height,
            self.panel.translated_font_size * 2,
        )

    def test_window_is_movable_and_resizable(self):
        self.assertTrue(self.panel.window.isMovable())
        self.assertFalse(
            self.panel.window.isMovableByWindowBackground()
        )
        self.assertTrue(
            self.panel.window.styleMask()
            & NSWindowStyleMaskResizable
        )
        self.assertFalse(
            self.panel.window.styleMask()
            & NSWindowStyleMaskNonactivatingPanel
        )
        self.assertFalse(self.panel.window.becomesKeyOnlyIfNeeded())
        self.assertEqual(
            tuple(self.panel.window.contentMinSize()),
            (360.0, 140.0),
        )
        self.assertAlmostEqual(
            self.panel.window.backgroundColor().alphaComponent(),
            0.01,
        )
        self.assertFalse(self.panel.content_view.mouseDownCanMoveWindow())
        self.assertTrue(self.panel.drag_view.mouseDownCanMoveWindow())
        self.assertFalse(
            self.panel.background_view.mouseDownCanMoveWindow()
        )
        self.assertFalse(
            self.panel.document_view.mouseDownCanMoveWindow()
        )
        self.assertFalse(
            self.panel.document_view.translatesAutoresizingMaskIntoConstraints()
        )
        self.panel.window.contentView().layoutSubtreeIfNeeded()
        bounds = self.panel.content_view.bounds()
        drag_frame = self.panel.drag_view.frame()
        self.assertGreater(drag_frame.origin.x, bounds.origin.x)
        self.assertGreater(drag_frame.origin.y, bounds.origin.y)
        self.assertLess(
            drag_frame.origin.x + drag_frame.size.width,
            bounds.origin.x + bounds.size.width,
        )
        self.assertLess(
            drag_frame.origin.y + drag_frame.size.height,
            bounds.origin.y + bounds.size.height,
        )

    def test_display_preferences_update_existing_rows(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(1, "source", "translation")
        self.panel.apply_display_preferences(
            original_font_size=15,
            translated_font_size=21,
            always_on_top=True,
            background_opacity=0.64,
        )

        row = self.panel.rows[1]
        self.assertEqual(row.original_font_size, 15)
        self.assertEqual(row.translated_font_size, 21)
        self.assertEqual(self.panel.background_opacity, 0.64)

    def test_toolbar_controls_follow_state_and_delegate_actions(self):
        events = []
        self.panel.configure_controls(
            toggle_running=lambda: events.append("toggle"),
            stop=lambda: events.append("stop"),
            open_settings=lambda: events.append("settings"),
            pin_changed=lambda enabled: events.append(("pin", enabled)),
        )

        self.panel.refresh_controls(ApplicationState.RUNNING)
        self.assertEqual(self.panel.primary_button.toolTip(), "Pause")
        self.assertTrue(self.panel.stop_button.isEnabled())

        self.panel.toolbar_target.primaryAction_(None)
        self.panel.toolbar_target.stopAction_(None)
        self.panel.toolbar_target.openSettings_(None)
        self.panel.toolbar_target.togglePin_(None)

        self.assertEqual(
            events,
            ["toggle", "stop", "settings", ("pin", False)],
        )
        self.assertFalse(self.panel.always_on_top)
        self.assertEqual(self.panel.window.level(), NSNormalWindowLevel)
        self.assertEqual(
            self.panel.pin_button.toolTip(),
            "Allow window behind other windows",
        )

        self.panel.refresh_controls(ApplicationState.PAUSED)
        self.assertEqual(self.panel.primary_button.toolTip(), "Resume")
        self.panel.refresh_controls(ApplicationState.STARTING)
        self.assertFalse(self.panel.primary_button.isEnabled())
        self.assertFalse(self.panel.stop_button.isEnabled())

    def test_black_background_and_white_subtitle_colors(self):
        self.assertAlmostEqual(self.panel.background_view.opacity, 0.82)

        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(1, "source", "translation")
        row = self.panel.rows[1]
        self.assertAlmostEqual(
            row.source_label.textColor().alphaComponent(),
            0.72,
        )
        self.assertAlmostEqual(
            row.translation_label.textColor().alphaComponent(),
            1.0,
        )

    def test_live_updates_preserve_row_start_timestamp(self):
        with (
            patch("ui_macos.subtitle_panel.AppHelper.callAfter"),
            patch(
                "ui_macos.subtitle_panel.time.strftime",
                side_effect=["10:00:01", "10:00:05", "10:00:09"],
            ),
        ):
            self.panel.update_live_text(1, "", "hello")
            self.panel.update_live_text(1, "", "hello world")
            self.panel.update_text(1, "hello world.", "你好世界。")

        self.assertEqual(self.panel.rows[1].timestamp, "10:00:01")

    def test_display_modes_and_click_through_and_localization(self):
        modes = []
        locks = []
        self.panel.configure_controls(
            toggle_running=lambda: None,
            stop=lambda: None,
            open_settings=lambda: None,
            pin_changed=lambda _enabled: None,
            display_mode_changed=modes.append,
            click_through_changed=locks.append,
        )
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(1, "Hello", "你好")

        self.panel.toolbar_target.cycleDisplayMode_(None)
        self.assertEqual(modes, ["translated"])
        self.assertTrue(self.panel.rows[1].source_label.isHidden())
        self.assertFalse(self.panel.rows[1].translation_label.isHidden())

        self.panel.toolbar_target.cycleDisplayMode_(None)
        self.assertEqual(modes, ["translated", "original"])
        self.assertFalse(self.panel.rows[1].source_label.isHidden())
        self.assertTrue(self.panel.rows[1].translation_label.isHidden())

        with patch("ui_macos.subtitle_panel.AppHelper.callLater"):
            self.panel.toolbar_target.toggleClickThrough_(None)
        self.assertTrue(self.panel.click_through)
        self.assertTrue(self.panel.window.ignoresMouseEvents())
        self.assertTrue(self.panel.toolbar.isHidden())
        self.assertFalse(self.panel.header_status.isHidden())
        self.assertEqual(
            self.panel.header_status_label.stringValue(),
            "Locked · Unlock from menu bar",
        )
        self.assertEqual(locks, [True])

        self.panel.set_interface_language("zh")
        self.assertEqual(
            self.panel.header_status_label.stringValue(),
            "已锁定 · 从菜单栏解锁",
        )
        self.assertEqual(self.panel.primary_button.toolTip(), "开始")

        self.panel.set_click_through(False)
        self.assertFalse(self.panel.toolbar.isHidden())
        self.assertTrue(self.panel.header_status.isHidden())

    def test_header_status_states_without_idle_ready_pill(self):
        # Idle shows no status badge
        self.panel.refresh_controls(ApplicationState.IDLE)
        self.assertTrue(self.panel.header_status.isHidden())

        # Starting / reconnecting shows spinner + Connecting…
        self.panel.refresh_controls(ApplicationState.STARTING)
        self.panel.set_connecting(True)
        self.assertFalse(self.panel.header_status.isHidden())
        self.assertFalse(self.panel.connecting_spinner.isHidden())
        self.assertEqual(
            self.panel.header_status_label.stringValue(),
            "Connecting…",
        )

        # Actively listening shows audio meter only
        self.panel.set_connecting(False)
        self.panel.refresh_controls(ApplicationState.RUNNING)
        self.assertFalse(self.panel.header_status.isHidden())
        self.assertFalse(self.panel.audio_meter.isHidden())
        self.assertTrue(self.panel.header_status_label.isHidden())

        # Reconnecting while running shows spinner again
        self.panel.set_connecting(True)
        self.assertFalse(self.panel.connecting_spinner.isHidden())
        self.assertTrue(self.panel.audio_meter.isHidden())
        self.panel.set_connecting(False)

        # Paused shows pause indicator + Paused
        self.panel.refresh_controls(ApplicationState.PAUSED)
        self.assertFalse(self.panel.header_status.isHidden())
        self.assertTrue(self.panel.audio_meter.isHidden())
        self.assertEqual(
            self.panel.header_status_label.stringValue(),
            "Paused",
        )

        # Locking preserves any active error banner without overwriting it
        self.panel.show_error("Connection failed", timeout_ms=0)
        self.panel.set_click_through(True)
        self.assertEqual(
            self.panel.banner.stringValue(),
            "Connection failed",
        )

    def test_records_preserves_full_session_history_beyond_ui_cap(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            for chunk_id in range(1, 211):
                self.panel.update_text(
                    chunk_id,
                    f"source {chunk_id}",
                    f"译文 {chunk_id}",
                )

        self.assertEqual(len(self.panel.ordered_ids), 200)
        exported = self.panel.records()
        self.assertEqual(len(exported), 210)
        self.assertEqual(exported[0].chunk_id, 1)
        self.assertEqual(exported[-1].chunk_id, 210)

    def test_clear_ignores_late_stale_chunk_updates(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(1, "first", "第一句")
            self.panel.update_text(2, "second", "")
            self.panel.clear(reset_sequence=False)
            # Late translation arriving for cleared chunk 2 must be ignored
            self.panel.update_text(2, "second", "第二句")
            self.assertEqual(self.panel.ordered_ids, [])
            # Newer chunk 3 is accepted
            self.panel.update_text(3, "third", "第三句")
            self.assertEqual(self.panel.ordered_ids, [3])

            # New session resets sequence so chunk 1 works again
            self.panel.clear(reset_sequence=True)
            self.panel.update_text(1, "fresh", "新会话")
            self.assertEqual(self.panel.ordered_ids, [1])

    def test_original_mode_font_size_and_disabled_translation_locks_mode_button(self):
        self.panel.apply_display_preferences(
            original_font_size=14,
            translated_font_size=22,
            always_on_top=True,
            background_opacity=0.82,
            display_mode="original",
        )
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(1, "Hello", "你好")

        row = self.panel.rows[1]
        self.assertEqual(row.source_label.font().pointSize(), 14)

        self.panel.set_translation_enabled(False)
        self.assertFalse(self.panel.mode_button.isEnabled())
        self.panel.set_translation_enabled(True)
        self.assertTrue(self.panel.mode_button.isEnabled())

    def test_latest_row_emphasized_and_older_rows_dimmed(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.update_text(1, "first", "第一句")
            self.panel.update_text(2, "second", "第二句")

        self.assertAlmostEqual(
            self.panel.rows[1].translation_label.textColor().alphaComponent(),
            0.80,
            places=2,
        )
        self.assertAlmostEqual(
            self.panel.rows[2].translation_label.textColor().alphaComponent(),
            1.0,
            places=2,
        )

    def test_trimmed_row_late_translation_updates_export_without_recreating_ui_row(self):
        with patch("ui_macos.subtitle_panel.AppHelper.callAfter"):
            self.panel.set_sentence_timing(1, 500, 1800)
            self.panel.update_text(1, "very first line", "")
            for chunk_id in range(2, 206):
                self.panel.update_text(chunk_id, f"line {chunk_id}", f"译文 {chunk_id}")

            # Row 1 was trimmed from UI; late translation must not recreate it
            self.assertNotIn(1, self.panel.rows)
            self.panel.update_text(1, "", "迟到的第一句译文")

        self.assertNotIn(1, self.panel.rows)
        self.assertEqual(len(self.panel.ordered_ids), 200)
        first = self.panel.records()[0]
        self.assertEqual(first.chunk_id, 1)
        self.assertEqual(first.original, "very first line")
        self.assertEqual(first.translated, "迟到的第一句译文")
        self.assertEqual((first.begin_ms, first.end_ms), (500, 1800))

    def test_locked_header_expands_at_min_width_and_centers_in_header(self):
        self.panel.window.setFrame_display_(
            NSMakeRect(0, 0, 360, 180),
            False,
        )
        self.panel.window.contentView().layoutSubtreeIfNeeded()
        root = self.panel.content_view
        tb = self.panel.toolbar.convertRect_toView_(
            self.panel.toolbar.bounds(),
            root,
        )
        # Toolbar centerY should sit 19pt below top of 38pt header bar
        top_to_center = root.bounds().size.height - (tb.origin.y + tb.size.height / 2.0)
        self.assertAlmostEqual(top_to_center, 19.0, places=1)

        self.panel.set_click_through(True)
        root.layoutSubtreeIfNeeded()
        self.assertTrue(self.panel.header_trailing_locked.isActive())
        self.assertFalse(self.panel.header_trailing_unlocked.isActive())
        hs = self.panel.header_status.convertRect_toView_(
            self.panel.header_status.bounds(),
            root,
        )
        self.assertGreater(hs.size.width, 150.0)

    def test_inactive_tooltips_and_toolbar_hover_state(self):
        self.assertTrue(
            self.panel.window.allowsToolTipsWhenApplicationIsInactive()
        )
        self.assertIn("Bilingual", self.panel.mode_button.toolTip())
        self.panel.set_interface_language("zh")
        self.assertEqual(
            self.panel.mode_button.toolTip(),
            "字幕显示模式：双语对照（原文 + 译文）",
        )

        # Updating tracking areas and tooltips must preserve AppKit's NSToolTipManager
        # tracking area alongside our custom hover tracking area.
        for width in (26, 28, 26):
            self.panel.mode_button.setFrame_(NSMakeRect(0, 0, width, 26))
            self.panel.mode_button.updateTrackingAreas()
        self.panel.mode_button.setToolTip_("字幕显示模式：仅译文")
        self.panel.mode_button.updateTrackingAreas()

        owners = [
            type(area.owner()).__name__
            for area in (self.panel.mode_button.trackingAreas() or [])
        ]
        self.assertIn("NSToolTipManager", owners)
        self.assertIn("HoverToolbarButton", owners)

        self.panel.mode_button.mouseEntered_(None)
        self.assertTrue(self.panel.mode_button.hovered)
        self.panel.mode_button.mouseExited_(None)
        self.assertFalse(self.panel.mode_button.hovered)

    def test_top_chrome_auto_hides_after_inactivity_and_wakes_on_activity(self):
        scheduled = []

        def fake_call_later(delay, callback, *args):
            scheduled.append((delay, callback, args))

        with patch(
            "ui_macos.subtitle_panel.AppHelper.callLater",
            side_effect=fake_call_later,
        ):
            self.panel.refresh_controls(ApplicationState.RUNNING)
            self.panel.note_chrome_activity()
            self.assertEqual(len(scheduled), 1)
            delay, callback, args = scheduled[-1]
            self.assertEqual(delay, 5.0)

            # Hovering a button before timeout, then letting the 5s timer fire hides
            # the entire top chrome, clears hover highlight, and stops hidden buttons
            # from intercepting clicks or drags.
            self.panel.window.contentView().layoutSubtreeIfNeeded()
            visible_scroll_height = self.panel.scroll_view.frame().size.height
            btn_rect_in_root = self.panel.content_view.convertRect_fromView_(
                self.panel.stop_button.alignmentRectForFrame_(
                    self.panel.stop_button.bounds()
                ),
                self.panel.stop_button,
            )
            stop_center_root = (
                btn_rect_in_root.origin.x + btn_rect_in_root.size.width / 2.0,
                btn_rect_in_root.origin.y + btn_rect_in_root.size.height / 2.0,
            )
            self.assertIs(
                self.panel.content_view.hitTest_(stop_center_root),
                self.panel.stop_button,
            )

            self.panel.mode_button.mouseEntered_(None)
            self.assertTrue(self.panel.mode_button.hovered)
            callback(*args)

            self.assertTrue(self.panel.chrome_hidden)
            self.assertFalse(self.panel.mode_button.hovered)
            self.assertTrue(self.panel.toolbar.isHidden())
            self.assertAlmostEqual(self.panel.toolbar.alphaValue(), 0.0)
            self.assertAlmostEqual(self.panel.header_background.alphaValue(), 0.0)
            self.assertAlmostEqual(self.panel.header_status.alphaValue(), 0.0)
            for button in self.panel._window_buttons():
                self.assertTrue(button.isHidden())
                self.assertAlmostEqual(button.alphaValue(), 0.0)
            # Reclaimed top header space expands the subtitle viewport by 32pt, and
            # hidden buttons no longer intercept clicks.
            self.assertAlmostEqual(
                self.panel.scroll_view.frame().size.height,
                visible_scroll_height + 32.0,
                places=1,
            )
            self.assertIsNot(
                self.panel.content_view.hitTest_(stop_center_root),
                self.panel.stop_button,
            )

            # Moving pointer inside mode_button wakes chrome immediately, restores
            # viewport top inset, hit-testing, and button hover highlight in place.
            mode_rect_in_win = self.panel.mode_button.convertRect_toView_(
                self.panel.mode_button.alignmentRectForFrame_(
                    self.panel.mode_button.bounds()
                ),
                None,
            )
            mode_center_win = (
                mode_rect_in_win.origin.x + mode_rect_in_win.size.width / 2.0,
                mode_rect_in_win.origin.y + mode_rect_in_win.size.height / 2.0,
            )
            with patch.object(
                self.panel,
                "_current_window_mouse_location",
                return_value=mode_center_win,
            ):
                self.panel.content_view.mouseMoved_(None)

            self.assertFalse(self.panel.chrome_hidden)
            self.assertFalse(self.panel.toolbar.isHidden())
            self.assertAlmostEqual(
                self.panel.scroll_view.frame().size.height,
                visible_scroll_height,
                places=1,
            )
            self.assertTrue(self.panel.mode_button.hovered)
            self.assertIs(
                self.panel.content_view.hitTest_(stop_center_root),
                self.panel.stop_button,
            )
            self.assertAlmostEqual(self.panel.toolbar.alphaValue(), 1.0)
            self.assertAlmostEqual(self.panel.header_background.alphaValue(), 1.0)
            self.assertAlmostEqual(self.panel.header_status.alphaValue(), 1.0)
            for button in self.panel._window_buttons():
                self.assertFalse(button.isHidden())
                self.assertAlmostEqual(button.alphaValue(), 1.0)
            self.assertEqual(len(scheduled), 2)

            # Stale generation callback does not re-hide chrome.
            callback(*args)
            self.assertFalse(self.panel.chrome_hidden)

            # Connecting state while RUNNING reveals chrome and suppresses auto-hide,
            # while pausing with stale connecting=True still allows auto-hide.
            delay2, callback2, args2 = scheduled[-1]
            callback2(*args2)
            self.assertTrue(self.panel.chrome_hidden)
            self.panel.set_connecting(True)
            self.assertFalse(self.panel.chrome_hidden)
            self.assertAlmostEqual(self.panel.header_status.alphaValue(), 1.0)

            self.panel.refresh_controls(ApplicationState.PAUSED)
            self.assertEqual(len(scheduled), 3)
            delay_paused, callback_paused, args_paused = scheduled[-1]
            self.assertEqual(delay_paused, 5.0)
            callback_paused(*args_paused)
            self.assertTrue(self.panel.chrome_hidden)
            self.assertTrue(self.panel.toolbar.isHidden())

            # Resuming back to RUNNING while connecting is still True reveals chrome
            # until set_connecting(False) clears it.
            self.panel.refresh_controls(ApplicationState.RUNNING)
            self.assertFalse(self.panel.chrome_hidden)
            self.panel.set_connecting(False)
            self.assertEqual(len(scheduled), 4)
            delay3, callback3, args3 = scheduled[-1]
            self.assertEqual(delay3, 5.0)
            callback3(*args3)
            self.assertTrue(self.panel.chrome_hidden)

            # Locking restores locked header visibility while keeping toolbar hidden.
            self.panel.set_click_through(True)
            self.assertFalse(self.panel.chrome_hidden)
            self.assertTrue(self.panel.toolbar.isHidden())
            self.assertAlmostEqual(self.panel.header_status.alphaValue(), 1.0)
            self.assertAlmostEqual(self.panel.header_background.alphaValue(), 1.0)
            for button in self.panel._window_buttons():
                self.assertFalse(button.isHidden())

    def test_popup_menu_close_resyncs_button_hover_state(self):
        self.panel.window.contentView().layoutSubtreeIfNeeded()
        mode_rect_in_win = self.panel.mode_button.convertRect_toView_(
            self.panel.mode_button.alignmentRectForFrame_(
                self.panel.mode_button.bounds()
            ),
            None,
        )
        mode_center_win = (
            mode_rect_in_win.origin.x + mode_rect_in_win.size.width / 2.0,
            mode_rect_in_win.origin.y + mode_rect_in_win.size.height / 2.0,
        )

        class _FakeMenu:
            def initWithTitle_(self, _title):
                return self

            def setAutoenablesItems_(self, _flag):
                pass

            def addItem_(self, _item):
                pass

            def popUpMenuPositioningItem_atLocation_inView_(
                self, _item, _loc, _view
            ):
                pass

        class _FakeMenuClass:
            @staticmethod
            def alloc():
                return _FakeMenu()

        with (
            patch("ui_macos.subtitle_panel.AppHelper.callLater"),
            patch("ui_macos.subtitle_panel.NSMenu", _FakeMenuClass),
        ):
            with patch.object(
                self.panel,
                "_current_window_mouse_location",
                return_value=mode_center_win,
            ):
                self.panel.show_display_mode_menu(self.panel.mode_button)
            self.assertTrue(self.panel.mode_button.hovered)

            with patch.object(
                self.panel,
                "_current_window_mouse_location",
                return_value=(-100.0, -100.0),
            ):
                self.panel.show_display_mode_menu(self.panel.mode_button)
            self.assertFalse(self.panel.mode_button.hovered)

    def test_chrome_auto_hide_reclaims_space_and_keeps_tail_following(self):
        scheduled = []

        with (
            patch(
                "ui_macos.subtitle_panel.AppHelper.callAfter",
                side_effect=lambda cb, *a: cb(*a),
            ),
            patch(
                "ui_macos.subtitle_panel.AppHelper.callLater",
                side_effect=lambda delay, cb, *a: scheduled.append((delay, cb, a)),
            ),
        ):
            for chunk_id in range(1, 15):
                self.panel.update_text(
                    chunk_id,
                    f"Sentence {chunk_id} " * 8,
                    f"第 {chunk_id} 句译文 " * 6,
                )
            clip = self.panel.scroll_view.contentView()
            visible_height = clip.bounds().size.height
            self.panel.note_chrome_activity()
            _, cb, args = scheduled[-1]
            cb(*args)

            # Viewport grows by 32pt and stays pinned to the bottom.
            expanded_height = clip.bounds().size.height
            self.assertAlmostEqual(expanded_height, visible_height + 32.0, places=1)
            expected_bottom = max(
                0.0,
                self.panel.document_view.frame().size.height - expanded_height,
            )
            self.assertAlmostEqual(clip.bounds().origin.y, expected_bottom, places=1)

            # Waking chrome restores viewport height and stays pinned to the bottom.
            self.panel.note_chrome_activity()
            restored_height = clip.bounds().size.height
            self.assertAlmostEqual(restored_height, visible_height, places=1)
            expected_bottom_restored = max(
                0.0,
                self.panel.document_view.frame().size.height - restored_height,
            )
            self.assertAlmostEqual(
                clip.bounds().origin.y,
                expected_bottom_restored,
                places=1,
            )

    def test_chrome_auto_hide_preserves_history_scroll_near_bottom(self):
        scheduled = []

        with (
            patch(
                "ui_macos.subtitle_panel.AppHelper.callAfter",
                side_effect=lambda cb, *a: cb(*a),
            ),
            patch(
                "ui_macos.subtitle_panel.AppHelper.callLater",
                side_effect=lambda delay, cb, *a: scheduled.append((delay, cb, a)),
            ),
        ):
            for chunk_id in range(1, 15):
                self.panel.update_text(
                    chunk_id,
                    f"Sentence {chunk_id} " * 8,
                    f"第 {chunk_id} 句译文 " * 6,
                )
            clip = self.panel.scroll_view.contentView()
            initial_bottom = max(
                0.0,
                self.panel.document_view.frame().size.height
                - clip.bounds().size.height,
            )
            # Scroll up 50pt from bottom to read history (exits tail following)
            clip.scrollToPoint_((0, initial_bottom - 50.0))
            self.panel.scroll_view.reflectScrolledClipView_(clip)

            self.panel.note_chrome_activity()
            _, cb, args = scheduled[-1]
            cb(*args)

            # Chrome hid (+32pt viewport): must NOT jump to bottom; distance from
            # bottom remains ~50pt so the lines being read stay visually steady.
            expanded_bottom = max(
                0.0,
                self.panel.document_view.frame().size.height
                - clip.bounds().size.height,
            )
            self.assertAlmostEqual(
                expanded_bottom - clip.bounds().origin.y,
                50.0,
                places=1,
            )

            # A subsequent subtitle update must NOT snap the user back to bottom.
            origin_before_update = clip.bounds().origin.y
            self.panel.update_text(
                15,
                "New incoming line while reading history.",
                "阅读历史时新到达的字幕。",
            )
            self.assertAlmostEqual(
                clip.bounds().origin.y,
                origin_before_update,
                places=1,
            )

            # Waking chrome back up preserves the reading position without jumping.
            self.panel.note_chrome_activity()
            self.assertAlmostEqual(
                clip.bounds().origin.y,
                origin_before_update + 32.0,
                places=1,
            )


if __name__ == "__main__":
    unittest.main()
