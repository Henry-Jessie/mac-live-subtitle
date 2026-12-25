import re
import threading

from PyObjCTools import AppHelper

from core.application_controller import ApplicationController, ApplicationState
from core.pipeline import Pipeline
from ui_macos.events import AppKitPipelineEvents
from ui_macos.settings_localization import settings_text


STOP_TIMEOUT_SECONDS = 15

_PRIVACY_SCREEN_CAPTURE_URL = (
    "x-apple.systempreferences:"
    "com.apple.preference.security?Privacy_ScreenCapture"
)
_PRIVACY_MICROPHONE_URL = (
    "x-apple.systempreferences:"
    "com.apple.preference.security?Privacy_Microphone"
)
_RECONNECT_RE = re.compile(
    r"^Connection lost, reconnecting \((\d+)/(\d+)\)…$"
)


def _permission_settings_url(message: str) -> str | None:
    lower = (message or "").lower()
    if "not found" in lower or "not running" in lower:
        return None
    if (
        "allow microphone" in lower
        or "microphone permission" in lower
        or ("microphone" in lower and ("permission" in lower or "denied" in lower))
    ):
        return _PRIVACY_MICROPHONE_URL
    if (
        "screencapturekit cannot access" in lower
        or "screen recording" in lower
        or "screen & system audio" in lower
    ):
        return _PRIVACY_SCREEN_CAPTURE_URL
    return None


class NativeApplicationController:
    def __init__(self, settings_store, subtitle_panel, interface_language: str = "en"):
        self.lifecycle = ApplicationController()
        self.settings_store = settings_store
        self.subtitle_panel = subtitle_panel
        self.interface_language = interface_language
        self.state_changed = None
        self.stop_completion = None
        self.start_generation = 0
        self.start_thread = None
        self.stop_thread = None

    @property
    def state(self) -> ApplicationState:
        return self.lifecycle.state

    def set_interface_language(self, language: str) -> None:
        self.interface_language = language

    def _t(self, key: str) -> str:
        return settings_text(self.interface_language, key)

    def _localize_status(self, message: str) -> str:
        normalized = (message or "").strip()
        mapping = {
            "Starting…": "status.starting",
            "Connecting…": "status.connecting",
            "Connected": "status.connected",
            "Paused": "status.paused",
        }
        key = mapping.get(normalized)
        if key:
            return self._t(key)
        match = _RECONNECT_RE.match(normalized)
        if match:
            return self._t("status.reconnecting").format(
                attempt=match.group(1),
                total=match.group(2),
            )
        return normalized

    def _set_panel_audio_level(self, level: float) -> None:
        setter = getattr(self.subtitle_panel, "set_audio_level", None)
        if callable(setter):
            setter(level)

    def _set_panel_connecting(self, connecting: bool) -> None:
        setter = getattr(self.subtitle_panel, "set_connecting", None)
        if callable(setter):
            setter(connecting)

    def _clear_panel_for_new_session(self) -> None:
        try:
            self.subtitle_panel.clear(reset_sequence=True)
        except TypeError:
            self.subtitle_panel.clear()

    def _show_panel_error(self, message: str, *, timeout_ms: int) -> None:
        privacy_url = _permission_settings_url(message)
        show_error = self.subtitle_panel.show_error
        if privacy_url is not None:
            try:
                show_error(message, timeout_ms=timeout_ms, action_url=privacy_url)
                return
            except TypeError:
                pass
        show_error(message, timeout_ms=timeout_ms)

    def toggle_running(self) -> None:
        if self.state is ApplicationState.RUNNING:
            self.lifecycle.pause()
            self._set_panel_audio_level(0.0)
            self._notify_state()
            return

        if self.state is ApplicationState.PAUSED:
            if self.lifecycle.resume():
                self._notify_state()
                return
            self._start_pipeline(preserve_display=True)
            return

        if self.state in {ApplicationState.IDLE, ApplicationState.FAILED}:
            self._start_pipeline(preserve_display=False)

    def stop(self, completion=None) -> None:
        if self.state is ApplicationState.STOPPING:
            if completion is not None:
                self.stop_completion = completion
            return
        self.start_generation += 1
        pipeline = self.lifecycle.begin_stop()
        self.stop_completion = completion
        self._set_panel_connecting(False)
        self._set_panel_audio_level(0.0)
        self._notify_state()
        if pipeline is None:
            self.lifecycle.complete_stop(None)
            self.subtitle_panel.show_status("", timeout_ms=0)
            self._notify_state()
            self._finish_stop_completion()
            return

        def stop_pipeline():
            pipeline.stop()

        self.stop_thread = threading.Thread(
            target=stop_pipeline,
            daemon=True,
        )
        self.stop_thread.start()
        AppHelper.callLater(
            STOP_TIMEOUT_SECONDS,
            self._stop_timed_out,
            pipeline,
        )

    def _start_pipeline(self, *, preserve_display: bool) -> None:
        self.start_generation += 1
        generation = self.start_generation
        self.lifecycle.begin_start()
        if not preserve_display:
            self._clear_panel_for_new_session()
        self._set_panel_audio_level(0.0)
        self._set_panel_connecting(True)
        self.subtitle_panel.show_status(self._t("status.starting"), timeout_ms=0)
        self._notify_state()

        events = AppKitPipelineEvents(self)

        def create_pipeline():
            try:
                settings = self.settings_store.pipeline_settings()
                pipeline = Pipeline(settings=settings, events=events)
                events.bind_pipeline(pipeline)
                AppHelper.callAfter(
                    self._pipeline_ready,
                    generation,
                    pipeline,
                )
            except Exception as exc:
                AppHelper.callAfter(
                    self._startup_failed,
                    generation,
                    exc,
                )

        self.start_thread = threading.Thread(
            target=create_pipeline,
            daemon=True,
        )
        self.start_thread.start()

    def _pipeline_ready(self, generation: int, pipeline) -> None:
        if (
            generation != self.start_generation
            or self.state is not ApplicationState.STARTING
        ):
            pipeline.stop()
            return
        self.lifecycle.pipeline_ready(pipeline)
        self.subtitle_panel.set_translation_enabled(
            pipeline.translation_enabled
        )
        self._set_panel_connecting(True)
        self.subtitle_panel.show_status(
            self._t("status.connecting"),
            timeout_ms=0,
        )
        self._notify_state()

    def _startup_failed(
        self,
        generation: int,
        error: BaseException,
    ) -> None:
        if (
            generation != self.start_generation
            or self.state is not ApplicationState.STARTING
        ):
            return
        message = f"{type(error).__name__}: {error}"
        self.lifecycle.startup_failed(message)
        self._set_panel_connecting(False)
        self._show_panel_error(
            f"{self._t('error.init_prefix')}{message}",
            timeout_ms=0,
        )
        self._notify_state()

    def _finish_stop_completion(self) -> None:
        completion = self.stop_completion
        self.stop_completion = None
        if completion is not None:
            completion()

    def _stop_timed_out(self, pipeline) -> None:
        if (
            self.state is not ApplicationState.STOPPING
            or not self.lifecycle.accepts(pipeline)
        ):
            return
        self.lifecycle.record_error(
            pipeline,
            self._t("error.stop_timeout").format(seconds=STOP_TIMEOUT_SECONDS),
        )
        self.pipeline_stopped(pipeline)

    def pipeline_text(
        self,
        pipeline,
        chunk_id: int,
        original: str,
        translated: str,
    ) -> None:
        if self.lifecycle.accepts(pipeline):
            self.subtitle_panel.update_text(
                chunk_id,
                original,
                translated,
            )

    def pipeline_live_text(
        self,
        pipeline,
        chunk_id: int,
        confirmed: str,
        interim: str,
    ) -> None:
        if self.lifecycle.accepts(pipeline):
            self.subtitle_panel.update_live_text(
                chunk_id,
                confirmed,
                interim,
            )

    def pipeline_audio_level(self, pipeline, level: float) -> None:
        if self.lifecycle.accepts(pipeline):
            self._set_panel_audio_level(level)

    def pipeline_sentence_timing(
        self,
        pipeline,
        chunk_id: int,
        begin_ms: int | None,
        end_ms: int | None,
    ) -> None:
        if self.lifecycle.accepts(pipeline):
            updater = getattr(self.subtitle_panel, "set_sentence_timing", None)
            if callable(updater):
                updater(chunk_id, begin_ms, end_ms)

    def pipeline_error(self, pipeline, message: str) -> None:
        if self.lifecycle.record_error(pipeline, message):
            self._show_panel_error(
                f"{self._t('error.pipeline_prefix')}{self.lifecycle.last_error}",
                timeout_ms=8000,
            )

    def pipeline_status(
        self,
        pipeline,
        message: str,
        timeout_ms: int,
    ) -> None:
        if not self.lifecycle.accepts(pipeline):
            return
        normalized = (message or "").strip()
        if normalized == "Connected":
            self._set_panel_connecting(False)
        elif normalized == "Connecting…" or _RECONNECT_RE.match(normalized):
            self._set_panel_connecting(True)
        self.subtitle_panel.show_status(
            self._localize_status(message),
            timeout_ms=timeout_ms,
        )

    def pipeline_stopped(self, pipeline) -> None:
        if not self.lifecycle.pipeline_stopped(pipeline):
            return
        self._set_panel_connecting(False)
        self._set_panel_audio_level(0.0)
        if self.lifecycle.last_error:
            self._show_panel_error(
                f"{self._t('error.stopped_prefix')}{self.lifecycle.last_error}",
                timeout_ms=0,
            )
        else:
            self.subtitle_panel.show_status("", timeout_ms=0)
        self._notify_state()
        self._finish_stop_completion()

    def _notify_state(self) -> None:
        if self.state_changed is not None:
            self.state_changed(self.state)
