import json
import random
import threading
import time
import uuid

from core.asr_models import (
    supports_semantic_punctuation,
    supports_vad_model,
)
from core.translation_scheduler import TranslationScheduler


_FATAL_ERROR_TOKENS = (
    "invalidapikey",
    "invalid_api_key",
    "unauthorized",
    "accessdenied",
    "forbidden",
    "arrearage",
    "invalidparameter",
    "modelnotfound",
    "nosuchmodel",
    "handshake status 401",
    "handshake status 403",
    "401 unauthorized",
    "403 forbidden",
)


def is_fatal_asr_error(error_code: str, error_message: str) -> bool:
    haystack = f"{error_code or ''} {error_message or ''}".lower()
    return any(token in haystack for token in _FATAL_ERROR_TOKENS)


def build_run_task_payload(
    task_id: str,
    settings,
    *,
    sample_rate: int,
    model: str,
) -> dict:
    params: dict[str, object] = {
        "format": "pcm",
        "sample_rate": int(sample_rate),
        "heartbeat": True,
    }
    semantic_supported = supports_semantic_punctuation(model)
    use_semantic = bool(
        semantic_supported
        and getattr(settings, "funasr_realtime_semantic_punctuation", True)
    )
    if semantic_supported:
        params["semantic_punctuation_enabled"] = use_semantic

    if not use_semantic:
        max_silence = int(
            getattr(settings, "funasr_realtime_max_sentence_silence", 0) or 0
        )
        if max_silence > 0:
            params["max_sentence_silence"] = max_silence
        if getattr(settings, "funasr_realtime_multi_threshold", False):
            params["multi_threshold_mode_enabled"] = True

    if supports_vad_model(model):
        vad_model = (
            getattr(settings, "funasr_realtime_vad_model", "") or ""
        ).strip()
        if vad_model:
            params["vad_model"] = vad_model

    vocabulary_id = (
        getattr(settings, "funasr_realtime_vocabulary_id", "") or ""
    ).strip()
    if vocabulary_id:
        params["vocabulary_id"] = vocabulary_id

    lang = (getattr(settings, "source_language", None) or "").strip()
    if lang:
        params["language_hints"] = [lang]

    return {
        "header": {
            "action": "run-task",
            "task_id": task_id,
            "streaming": "duplex",
        },
        "payload": {
            "task_group": "audio",
            "task": "asr",
            "function": "recognition",
            "model": model,
            "parameters": params,
            "input": {},
        },
    }


def run_funasr_realtime(pipeline) -> None:
    """DashScope real-time ASR (Qwen-Audio-3.1-ASR-Streaming / Fun-ASR-Realtime).

    Protocol (duplex):
      client -> {"header": {"action": "run-task", ...}, "payload": {...}}
      server -> {"header": {"event": "task-started", ...}}
      client -> binary PCM16 frames (16kHz mono)
      server -> {"header": {"event": "result-generated"},
                 "payload": {"output": {"sentence": {"text", "begin_time",
                             "end_time", "sentence_end"},
                             "stash": {"text", ...}}}}
      client -> {"header": {"action": "finish-task", ...}, "payload": {"input": {}}}
      server -> {"header": {"event": "task-finished"|"task-failed", ...}}

    Every result-generated carries the FULL text of the current sentence:
    interim events replace the live subtitle line wholesale, sentence_end
    commits the sentence verbatim. No client-side delta computation or
    segmentation anywhere.
    """
    import numpy as np
    import websocket
    from core.proxy import websocket_proxy_options

    settings = pipeline.settings
    sr = int(settings.sample_rate)
    if sr <= 0:
        raise ValueError(f"Invalid sample_rate={sr}")
    if sr not in (8000, 16000):
        print(f"[ASR] Warning: DashScope ASR expects 8/16kHz PCM16. Current sample_rate={sr}.")

    model = (settings.funasr_realtime_model or "fun-asr-realtime").strip()
    url = (
        (settings.funasr_realtime_ws_url or "").strip()
        or "wss://dashscope.aliyuncs.com/api-ws/v1/inference"
    )

    api_key = (settings.funasr_realtime_api_key or "").strip()
    if not api_key:
        raise RuntimeError(
            "ASR API key is not configured. "
            "Open Settings → Transcription and enter an API key."
        )
    proxy_options = websocket_proxy_options(
        settings.funasr_realtime_proxy_url
    )

    headers = [f"Authorization: Bearer {api_key}"]

    sentence_id = 1
    last_committed_key: tuple[str, int] | None = None
    last_committed_text = ""
    last_interim = ""
    timeline_offset_ms = 0

    translation_scheduler = None
    if (
        getattr(pipeline, "translation_enabled", False)
        and getattr(pipeline, "translator", None) is not None
    ):
        translation_scheduler = TranslationScheduler(
            translate=lambda text, interim: pipeline._translate_text(
                text,
                interim=interim,
                record_context=False,
            ),
            commit_final=pipeline._commit_translation,
            on_interim=lambda sid, translated: pipeline.events.on_text(
                sid,
                "",
                translated,
            ),
            on_final=lambda sid, source, translated: pipeline.events.on_text(
                sid,
                source,
                translated,
            ),
            on_final_failure=lambda sid, source: pipeline.events.on_text(
                sid,
                source,
                "[Translation Failed]",
            ),
        )

    event_log = None
    event_log_path = (settings.funasr_realtime_event_log or "").strip()
    if event_log_path:
        try:
            event_log = open(event_log_path, "a", encoding="utf-8")
            print(f"[ASR] Logging sentence events to: {event_log_path}")
        except Exception as e:
            print(f"[ASR] Cannot open event log {event_log_path}: {type(e).__name__}: {e}")

    def _trim_for_log(text: str, max_len: int = 180) -> str:
        s = (text or "").replace("\n", "\\n")
        if len(s) <= max_len:
            return s
        return s[:max_len] + f"…(+{len(s) - max_len} chars)"

    def _status_emit(message: str, timeout_ms: int = 0) -> None:
        msg = (message or "").strip()
        if msg:
            print(f"[ASR] {msg}")
        pipeline.events.on_status(message, int(timeout_ms))

    def _error_emit(message: str) -> None:
        msg = (message or "").strip()
        if msg:
            print(f"[ASR] ERROR: {msg}")
        pipeline.events.on_error(message)

    def _log_event(kind: str, sentence: dict) -> None:
        if event_log is None:
            return
        try:
            event_log.write(
                json.dumps(
                    {
                        "ts": round(time.time(), 3),
                        "kind": kind,
                        "begin_time": sentence.get("begin_time"),
                        "end_time": sentence.get("end_time"),
                        "text": sentence.get("text") or "",
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            event_log.flush()
        except Exception:
            pass

    def _emit_timing(
        cid: int,
        begin_ms: int | None,
        end_ms: int | None,
    ) -> None:
        if begin_ms is None and end_ms is None:
            return
        signal_timing = getattr(pipeline, "_signal_sentence_timing", None)
        if not callable(signal_timing):
            return
        adj_begin = (
            timeline_offset_ms + int(begin_ms)
            if begin_ms is not None
            else None
        )
        adj_end = (
            timeline_offset_ms + int(end_ms)
            if end_ms is not None
            else None
        )
        signal_timing(cid, adj_begin, adj_end)

    def _show_interim(
        text: str,
        *,
        begin_ms: int | None = None,
        end_ms: int | None = None,
    ) -> None:
        t = (text or "").strip()
        if not t:
            return
        _emit_timing(sentence_id, begin_ms, end_ms)
        pipeline.events.on_live_text(sentence_id, "", t)
        if translation_scheduler is not None:
            translation_scheduler.submit_interim(sentence_id, t)

    def _commit_sentence(
        text: str,
        *,
        begin_ms: int | None = None,
        end_ms: int | None = None,
        dedup_key: tuple[str, int] | None = None,
    ) -> None:
        nonlocal sentence_id, last_committed_key, last_committed_text
        seg = (text or "").strip()
        if not seg:
            return
        if dedup_key is not None:
            if dedup_key == last_committed_key:
                return
            last_committed_key = dedup_key
        elif seg == last_committed_text:
            return
        last_committed_text = seg
        cid = sentence_id
        _emit_timing(cid, begin_ms, end_ms)
        if translation_scheduler is not None:
            # Empty translation preserves an already displayed interim result;
            # a row without one renders its standard ellipsis placeholder.
            pipeline.events.on_text(cid, seg, "")
            translation_scheduler.submit_final(cid, seg)
        else:
            pipeline.events.on_text(cid, seg, "")
        sentence_id = cid + 1

    def _is_paused() -> bool:
        pause_evt = getattr(pipeline, "_pause_evt", None)
        return pause_evt is not None and pause_evt.is_set()

    try:
        max_retries = 6
        retry = 0
        base_backoff_s = 0.5
        max_backoff_s = 8.0

        while getattr(pipeline, "running", False):
            stop_evt = threading.Event()
            task_started_evt = threading.Event()
            finishing_evt = threading.Event()
            err = {"msg": "", "fatal": False, "paused_idle": False}
            session_timing = {"max_ms": 0, "sent_samples": 0}
            listener_thread = None
            session_started_at = None
            ws_app = None
            task_id = uuid.uuid4().hex

            if retry <= 0:
                print(f"[ASR] Connecting URL: {url} (model={model})")
                _status_emit("Connecting…", 0)
            else:
                attempt = retry
                print(f"[ASR] Reconnecting URL: {url} ({attempt}/{max_retries})")
                _status_emit(f"Connection lost, reconnecting ({attempt}/{max_retries})…", 0)

            def _abort_session(stop_evt=stop_evt) -> None:
                stop_evt.set()
                try:
                    pipeline.audio.stop()
                except Exception:
                    pass

            def _on_open(ws, *, stop_evt=stop_evt, task_id=task_id) -> None:
                if stop_evt.is_set() or (not getattr(pipeline, "running", False)):
                    return
                print(f"[ASR] WebSocket opened: {url}")
                run_task = build_run_task_payload(
                    task_id,
                    settings,
                    sample_rate=sr,
                    model=model,
                )
                try:
                    params = run_task["payload"]["parameters"]
                    print(
                        f"[ASR] Sending run-task (model={model}, sr={params.get('sample_rate')}, "
                        f"semantic_punct={params.get('semantic_punctuation_enabled', 'n/a')}, "
                        f"vad_model={params.get('vad_model', 'default')}, "
                        f"hints={params.get('language_hints') or 'auto'})"
                    )
                    ws.send(json.dumps(run_task, ensure_ascii=False))
                except Exception as e:
                    err["msg"] = f"{type(e).__name__}: {e}"
                    _error_emit(f"ASR: run-task failed: {err['msg']}")
                    _abort_session()
                    try:
                        ws.close()
                    except Exception:
                        pass

            def _on_message(
                ws,
                message,
                *,
                stop_evt=stop_evt,
                task_started_evt=task_started_evt,
                finishing_evt=finishing_evt,
                task_id=task_id,
                session_timing=session_timing,
            ) -> None:
                nonlocal last_interim
                if stop_evt.is_set():
                    return
                if (
                    not getattr(pipeline, "running", False)
                    and not task_started_evt.is_set()
                    and not finishing_evt.is_set()
                ):
                    return
                try:
                    data = json.loads(message)
                except Exception:
                    return

                header = data.get("header") or {}
                event = header.get("event")

                if event == "task-started":
                    print(f"[ASR] task-started task_id={header.get('task_id') or '(unknown)'}")
                    task_started_evt.set()
                    _status_emit("Connected", 1500)
                    return

                if event == "result-generated":
                    payload = data.get("payload") or {}
                    output = payload.get("output") or {}
                    sentence = output.get("sentence")
                    if not isinstance(sentence, dict):
                        return
                    if sentence.get("heartbeat"):
                        return  # keep-alive packet, sentence_id=0 — skip
                    for key in ("begin_time", "end_time"):
                        val = sentence.get(key)
                        if isinstance(val, (int, float)) and val > session_timing["max_ms"]:
                            session_timing["max_ms"] = int(val)
                    text = (sentence.get("text") or "").strip()
                    if sentence.get("sentence_end"):
                        _log_event("end", sentence)
                        print(f"[ASR] sentence_end: {_trim_for_log(text, 200)}")
                        server_sid = sentence.get("sentence_id")
                        dedup_key = (
                            (task_id, int(server_sid))
                            if isinstance(server_sid, int) and server_sid > 0
                            else None
                        )
                        _commit_sentence(
                            text,
                            begin_ms=sentence.get("begin_time"),
                            end_ms=sentence.get("end_time"),
                            dedup_key=dedup_key,
                        )
                        last_interim = ""
                        # Qwen-Audio-3.1-ASR-Streaming includes provisional
                        # next-sentence text in output.sentence.stash alongside sentence_end.
                        stash = sentence.get("stash")
                        if not isinstance(stash, dict):
                            stash = output.get("stash")
                        if isinstance(stash, dict) and getattr(pipeline, "running", False):
                            stash_text = (stash.get("text") or "").strip()
                            if stash_text:
                                last_interim = stash_text
                                _show_interim(
                                    stash_text,
                                    begin_ms=stash.get("begin_time"),
                                    end_ms=stash.get("end_time"),
                                )
                    else:
                        if getattr(pipeline, "running", False):
                            if text != last_interim:
                                _log_event("interim", sentence)
                                last_interim = text
                            _show_interim(
                                text,
                                begin_ms=sentence.get("begin_time"),
                                end_ms=sentence.get("end_time"),
                            )
                    return

                if event == "task-finished":
                    print("[ASR] task-finished received")
                    _abort_session()
                    try:
                        ws.close()
                    except Exception:
                        pass
                    return

                if event == "task-failed":
                    emsg = (header.get("error_message") or "").strip()
                    ecode = (header.get("error_code") or "").strip()
                    if not emsg:
                        emsg = json.dumps(data, ensure_ascii=False)[:400]
                    if _is_paused() and not is_fatal_asr_error(ecode, emsg):
                        print(f"[ASR] Idle disconnect while paused ({ecode or 'timeout'}): will reconnect on resume")
                        err["paused_idle"] = True
                        _abort_session()
                        try:
                            ws.close()
                        except Exception:
                            pass
                        return
                    err["msg"] = emsg
                    err["fatal"] = is_fatal_asr_error(ecode, emsg)
                    _error_emit(f"ASR task-failed ({ecode or 'unknown'}): {emsg}")
                    _abort_session()
                    try:
                        ws.close()
                    except Exception:
                        pass
                    return

            def _on_error(_ws, error, *, stop_evt=stop_evt) -> None:
                msg = f"{type(error).__name__}: {error}"
                if _is_paused() and not is_fatal_asr_error("", msg):
                    print(f"[ASR] WebSocket closed while paused: {msg}")
                    err["paused_idle"] = True
                    _abort_session()
                    return
                if not getattr(pipeline, "running", False) and not finishing_evt.is_set():
                    _abort_session()
                    return
                err["msg"] = msg
                err["fatal"] = is_fatal_asr_error("", msg)
                _error_emit(f"ASR websocket error: {err['msg']}")
                _abort_session()

            def _on_close(_ws, close_status_code, close_msg, *, stop_evt=stop_evt) -> None:
                msg = close_msg if isinstance(close_msg, str) else str(close_msg or "")
                print(
                    f"[ASR] WebSocket closed: {url} "
                    f"(code={close_status_code}, msg={_trim_for_log(msg, 200)})"
                )
                if _is_paused() and not err["msg"]:
                    err["paused_idle"] = True
                _abort_session()

            try:
                setdefaulttimeout = getattr(websocket, "setdefaulttimeout", None)
                if callable(setdefaulttimeout):
                    setdefaulttimeout(8.0)
                ws_app = websocket.WebSocketApp(
                    url,
                    header=headers,
                    on_open=_on_open,
                    on_message=_on_message,
                    on_error=_on_error,
                    on_close=_on_close,
                )
                session_started_at = time.time()

                def _run_ws() -> None:
                    ws_app.run_forever(
                        ping_interval=10,
                        ping_timeout=5,
                        http_proxy_timeout=8.0,
                        **proxy_options,
                    )

                listener_thread = threading.Thread(target=_run_ws, daemon=True)
                listener_thread.start()

                # Wait for task-started, waking immediately on error, close, or user stop.
                start_deadline = time.monotonic() + 10.0
                while (
                    not task_started_evt.is_set()
                    and not stop_evt.is_set()
                    and getattr(pipeline, "running", False)
                    and time.monotonic() < start_deadline
                ):
                    task_started_evt.wait(timeout=0.05)

                if not task_started_evt.is_set():
                    if (
                        getattr(pipeline, "running", False)
                        and not stop_evt.is_set()
                        and not err["msg"]
                        and not err["paused_idle"]
                    ):
                        err["msg"] = "Timed out waiting for task-started"
                        _error_emit(f"ASR: {err['msg']}")
                    stop_evt.set()
                    try:
                        ws_app.close()
                    except Exception:
                        pass
                elif stop_evt.is_set() or not getattr(pipeline, "running", False):
                    stop_evt.set()
                    try:
                        ws_app.close()
                    except Exception:
                        pass
                else:
                    audio_gen = pipeline.audio.generator()
                    last_level_emit = 0.0
                    signal_level = getattr(pipeline, "_signal_audio_level", None)
                    try:
                        for frame in audio_gen:
                            if not getattr(pipeline, "running", False) or stop_evt.is_set():
                                break
                            if frame is None or len(frame) == 0:
                                continue

                            if _is_paused():
                                continue

                            audio_f32 = np.asarray(frame, dtype=np.float32).flatten()
                            if callable(signal_level):
                                now = time.monotonic()
                                if now - last_level_emit >= 0.12:
                                    rms = float(np.sqrt(np.mean(audio_f32 * audio_f32)))
                                    signal_level(min(1.0, rms * 6.0))
                                    last_level_emit = now

                            pcm16 = (np.clip(audio_f32, -1.0, 1.0) * 32767.0).astype("<i2", copy=False)
                            try:
                                if not ws_app.sock or not ws_app.sock.connected:
                                    err["msg"] = "WebSocket not connected"
                                    stop_evt.set()
                                    break
                                ws_app.send(pcm16.tobytes(), opcode=websocket.ABNF.OPCODE_BINARY)
                                session_timing["sent_samples"] += len(pcm16)
                            except Exception as e:
                                err["msg"] = f"{type(e).__name__}: {e}"
                                _error_emit(f"ASR send failed: {err['msg']}")
                                stop_evt.set()
                                break
                    finally:
                        if callable(signal_level):
                            signal_level(0.0)
                        try:
                            audio_gen.close()
                        except Exception:
                            pass

                    # Surface capture failures as pipeline errors
                    # (otherwise a stopped ScreenCaptureKit stream looks clean).
                    audio_err = getattr(pipeline.audio, "last_error", None)
                    if audio_err:
                        err["msg"] = f"Audio capture failed: {audio_err}"
                        _error_emit(err["msg"])
                        pipeline.running = False
                        stop_evt.set()

                    if ws_app and ws_app.sock and ws_app.sock.connected and not stop_evt.is_set():
                        finishing_evt.set()
                        try:
                            print("[ASR] Sending finish-task")
                            ws_app.send(
                                json.dumps(
                                    {
                                        "header": {
                                            "action": "finish-task",
                                            "task_id": task_id,
                                            "streaming": "duplex",
                                        },
                                        "payload": {"input": {}},
                                    },
                                    ensure_ascii=False,
                                )
                            )
                        except Exception as e:
                            print(f"[ASR] finish-task send failed: {type(e).__name__}: {e}")

                        stop_evt.wait(timeout=3.0)
                    finishing_evt.clear()
                    try:
                        if ws_app:
                            ws_app.close()
                    except Exception:
                        pass

            except Exception as e:
                err["msg"] = f"{type(e).__name__}: {e}"
                _error_emit(f"ASR: {err['msg']}")

            sent_audio_ms = int(round(session_timing["sent_samples"] * 1000.0 / sr))
            session_advance_ms = max(session_timing["max_ms"], sent_audio_ms)
            if session_advance_ms > 0:
                timeline_offset_ms += session_advance_ms

            try:
                pipeline.audio.stop()
            except Exception:
                pass

            if listener_thread:
                listener_thread.join(timeout=5.0)
                if listener_thread.is_alive():
                    _error_emit("ASR: listener thread did not stop in time")
                    pipeline.running = False
                    break

            if not getattr(pipeline, "running", False):
                break

            # Preserve any half-spoken interim row instead of overwriting it
            # when a new recognition session starts after reconnect.
            if last_interim:
                sentence_id += 1
                last_interim = ""

            if err["fatal"]:
                pipeline.running = False
                break

            pipeline_stop_evt = getattr(pipeline, "_stop_evt", None)

            if err["paused_idle"]:
                while getattr(pipeline, "running", False) and _is_paused():
                    if pipeline_stop_evt is not None:
                        if pipeline_stop_evt.wait(timeout=0.15):
                            break
                    else:
                        time.sleep(0.15)
                retry = 0
                continue

            last_err = (err.get("msg") or "").strip()
            if not last_err:
                break

            session_age_s = 0.0
            if session_started_at is not None:
                session_age_s = max(0.0, time.time() - session_started_at)
            if session_age_s >= 20.0:
                retry = 0

            retry += 1
            if retry > max_retries:
                pipeline.running = False
                break

            backoff = min(max_backoff_s, base_backoff_s * (2 ** (retry - 1)))
            backoff *= 1.0 + random.random() * 0.2
            print(f"[ASR] Reconnecting in {backoff:.2f}s (retry {retry}/{max_retries}): {last_err}")
            if pipeline_stop_evt is not None:
                if pipeline_stop_evt.wait(timeout=backoff):
                    break
            else:
                deadline = time.monotonic() + backoff
                while getattr(pipeline, "running", False):
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    time.sleep(min(0.1, remaining))

    finally:
        try:
            pipeline.audio.stop()
        except Exception:
            pass
        if translation_scheduler is not None:
            translation_scheduler.shutdown(drain_timeout=6.0)
        try:
            if event_log is not None:
                event_log.close()
        except Exception:
            pass
