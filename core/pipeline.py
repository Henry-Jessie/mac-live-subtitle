import threading
from typing import Protocol

from core.audio_capture import create_audio_capture
from core.settings import PipelineSettings
from core.translator import Translator


class PipelineEvents(Protocol):
    def on_text(
        self,
        chunk_id: int,
        original: str,
        translated: str,
    ) -> None: ...

    def on_live_text(
        self,
        chunk_id: int,
        confirmed: str,
        interim: str,
    ) -> None: ...

    def on_error(self, message: str) -> None: ...

    def on_status(self, message: str, timeout_ms: int) -> None: ...

    def on_stopped(self) -> None: ...


class Pipeline:
    def __init__(
        self,
        settings: PipelineSettings,
        events: PipelineEvents,
    ):
        self.settings = settings
        self.events = events
        self.running = True
        self._pause_evt = threading.Event()
        self._stop_evt = threading.Event()
        self.supports_soft_pause = settings.asr_backend == "funasr_realtime"

        settings.print_summary()

        capture_kwargs = {
            "sample_rate": settings.sample_rate,
            "step_size": settings.streaming_step_size,
        }
        if settings.audio_target_app_bundle_id:
            capture_kwargs["target_app_bundle_id"] = (
                settings.audio_target_app_bundle_id
            )
        self.audio = create_audio_capture(
            settings.audio_capture_backend,
            **capture_kwargs,
        )

        self.translation_enabled = settings.translation_enabled

        # LLM client needed only when translation is on
        if settings.translation_enabled:
            translator_kwargs = {
                "target_lang": settings.target_lang,
                "base_url": settings.api_base_url,
                "api_key": settings.api_key,
                "proxy_url": settings.translation_proxy_url,
                "model": settings.model,
                "extra_body": settings.translation_extra_body,
                "temperature": settings.translation_temperature,
                "debug": self._translation_debug_enabled(),
                "thinking": settings.translation_thinking,
            }
            if settings.translation_custom_prompt:
                translator_kwargs["custom_prompt"] = (
                    settings.translation_custom_prompt
                )
            self.translator = Translator(**translator_kwargs)
        else:
            self.translator = None

        self.thread = None

    def start(self):
        """Start the processing pipeline in a dedicated thread."""
        self.thread = threading.Thread(target=self.processing_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self._stop_evt.set()
        try:
            self._pause_evt.clear()
        except Exception:
            pass
        set_paused = getattr(self.audio, "set_paused", None)
        if callable(set_paused):
            try:
                set_paused(False)
            except Exception:
                pass
        try:
            self.audio.stop()
        except Exception:
            pass
        try:
            if self.thread and self.thread.is_alive():
                self.thread.join(timeout=2)
        except Exception:
            pass

    def pause(self):
        """Soft pause (keep backend alive) when supported."""
        if not self.supports_soft_pause:
            return
        self._pause_evt.set()
        set_paused = getattr(self.audio, "set_paused", None)
        if callable(set_paused):
            set_paused(True)
        self._signal_audio_level(0.0)

    def resume(self):
        """Resume from soft pause when supported."""
        if not self.supports_soft_pause:
            return
        set_paused = getattr(self.audio, "set_paused", None)
        if callable(set_paused):
            set_paused(False)
        self._pause_evt.clear()

    def _translation_debug_enabled(self) -> bool:
        return self.settings.translation_debug

    def _translate_text(
        self,
        text: str,
        *,
        trailing_context: str | None = None,
        interim: bool = False,
        record_context: bool = True,
    ) -> str:
        return self.translator.translate(
            text,
            debug=self._translation_debug_enabled(),
            trailing_context=trailing_context,
            interim=interim,
            record_context=record_context,
        )

    def _commit_translation(self, source: str, translated: str) -> None:
        self.translator.commit_translation(source, translated)

    def _signal_error(self, message: str) -> None:
        msg = (message or "").strip()
        if not msg:
            return
        self.events.on_error(msg)

    def _signal_status(self, message: str, timeout_ms: int = 0) -> None:
        msg = (message or "").strip()
        if not msg:
            return
        self.events.on_status(msg, int(timeout_ms))

    def _signal_audio_level(self, level: float) -> None:
        callback = getattr(self.events, "on_audio_level", None)
        if callback is not None:
            callback(max(0.0, min(1.0, float(level))))

    def _signal_sentence_timing(
        self,
        chunk_id: int,
        begin_ms: int | None,
        end_ms: int | None,
    ) -> None:
        callback = getattr(self.events, "on_sentence_timing", None)
        if callback is not None:
            callback(chunk_id, begin_ms, end_ms)

    def processing_loop(self):
        try:
            backend = (self.settings.asr_backend or "").strip().lower()

            if backend == "funasr_realtime":
                from asr.funasr_realtime import run_funasr_realtime

                run_funasr_realtime(self)
                return

            self._signal_error(f"Unsupported backend: {backend!r}")

        except Exception as e:
            self._signal_error(f"Pipeline error: {type(e).__name__}: {e}")
        finally:
            self._signal_audio_level(0.0)
            close_translator = getattr(self.translator, "close", None)
            if callable(close_translator):
                try:
                    close_translator()
                except Exception:
                    pass
            self.events.on_stopped()
