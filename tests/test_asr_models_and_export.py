import json
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from asr.funasr_realtime import (
    build_run_task_payload,
    is_fatal_asr_error,
    run_funasr_realtime,
)
from core.asr_models import (
    normalize_workspace_id,
    parse_dashscope_ws_url,
    resolve_dashscope_ws_url,
    supports_semantic_punctuation,
    supports_vad_model,
)
from core.export import (
    SubtitleRecord,
    format_markdown,
    format_plain_text,
    format_srt,
)
from tests.test_pipeline import make_settings


class ASRModelsTests(unittest.TestCase):
    def test_workspace_url_resolution_and_parsing(self):
        self.assertEqual(
            resolve_dashscope_ws_url("china", ""),
            "wss://dashscope.aliyuncs.com/api-ws/v1/inference",
        )
        self.assertEqual(
            resolve_dashscope_ws_url("international", ""),
            "wss://dashscope-intl.aliyuncs.com/api-ws/v1/inference",
        )
        ws_cn = resolve_dashscope_ws_url("china", "ws-demo01")
        self.assertEqual(
            ws_cn,
            "wss://ws-demo01.cn-beijing.maas.aliyuncs.com/api-ws/v1/inference",
        )
        self.assertEqual(parse_dashscope_ws_url(ws_cn), ("china", "ws-demo01"))

        ws_sg = resolve_dashscope_ws_url("international", "ws-intl02")
        self.assertEqual(
            ws_sg,
            "wss://ws-intl02.ap-southeast-1.maas.aliyuncs.com/api-ws/v1/inference",
        )
        self.assertEqual(
            parse_dashscope_ws_url(ws_sg),
            ("international", "ws-intl02"),
        )

    def test_invalid_workspace_id_rejected(self):
        with self.assertRaises(ValueError):
            normalize_workspace_id("bad workspace/id")

    def test_model_capability_detection(self):
        self.assertFalse(
            supports_semantic_punctuation("qwen-audio-3.1-asr-flash-streaming")
        )
        self.assertTrue(
            supports_vad_model("qwen-audio-3.1-asr-flash-streaming")
        )
        self.assertTrue(supports_semantic_punctuation("fun-asr-realtime"))
        self.assertFalse(supports_vad_model("fun-asr-realtime"))

    def test_build_run_task_payload_for_qwen_audio_31(self):
        settings = make_settings(
            funasr_realtime_model="qwen-audio-3.1-asr-flash-streaming",
            funasr_realtime_semantic_punctuation=True,
            funasr_realtime_max_sentence_silence=900,
            funasr_realtime_multi_threshold=True,
            funasr_realtime_vad_model="near_meeting_16k",
            funasr_realtime_vocabulary_id="vocab-123",
            source_language="en",
        )
        payload = build_run_task_payload(
            "task-1",
            settings,
            sample_rate=16000,
            model="qwen-audio-3.1-asr-flash-streaming",
        )
        params = payload["payload"]["parameters"]
        self.assertTrue(params["heartbeat"])
        self.assertNotIn("semantic_punctuation_enabled", params)
        self.assertEqual(params["max_sentence_silence"], 900)
        self.assertTrue(params["multi_threshold_mode_enabled"])
        self.assertEqual(params["vad_model"], "near_meeting_16k")
        self.assertEqual(params["vocabulary_id"], "vocab-123")
        self.assertEqual(params["language_hints"], ["en"])

    def test_build_run_task_payload_omits_vad_knobs_when_semantic_on(self):
        settings = make_settings(
            funasr_realtime_model="fun-asr-realtime",
            funasr_realtime_semantic_punctuation=True,
            funasr_realtime_max_sentence_silence=800,
            funasr_realtime_multi_threshold=True,
            funasr_realtime_vad_model="near_meeting_16k",
        )
        payload = build_run_task_payload(
            "task-2",
            settings,
            sample_rate=16000,
            model="fun-asr-realtime",
        )
        params = payload["payload"]["parameters"]
        self.assertTrue(params["heartbeat"])
        self.assertTrue(params["semantic_punctuation_enabled"])
        self.assertNotIn("max_sentence_silence", params)
        self.assertNotIn("multi_threshold_mode_enabled", params)
        self.assertNotIn("vad_model", params)

    def test_fatal_asr_error_detection(self):
        self.assertTrue(is_fatal_asr_error("InvalidApiKey", "bad key"))
        self.assertTrue(is_fatal_asr_error("", "Handshake status 401 Unauthorized"))
        self.assertTrue(is_fatal_asr_error("ModelNotFound", "unknown model"))
        self.assertFalse(is_fatal_asr_error("", "Connection reset by peer"))


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.records = [
            SubtitleRecord(
                chunk_id=1,
                timestamp="14:00:01",
                original="Hello world.",
                translated="你好世界。",
                begin_ms=500,
                end_ms=2750,
            ),
            SubtitleRecord(
                chunk_id=2,
                timestamp="14:00:05",
                original="Second line.",
                translated="[Translation Failed]",
                begin_ms=4000,
                end_ms=6000,
            ),
        ]

    def test_format_srt_bilingual_and_translated_only(self):
        srt = format_srt(self.records, mode="bilingual")
        self.assertIn("00:00:00,500 --> 00:00:02,750\nHello world.\n你好世界。", srt)
        self.assertNotIn("[Translation Failed]", srt)

        tr_only = format_srt(self.records, mode="translated")
        self.assertIn("00:00:00,500 --> 00:00:02,750\n你好世界。", tr_only)
        self.assertNotIn("Hello world.", tr_only)
        self.assertNotIn("Second line.", tr_only)
        self.assertNotIn("[Translation Failed]", tr_only)

    def test_format_markdown_and_plain_text(self):
        md = format_markdown(self.records, mode="bilingual")
        self.assertIn("- `14:00:01` Hello world.\n  **你好世界。**", md)

        md_tr = format_markdown(self.records, mode="translated")
        self.assertIn("你好世界。", md_tr)
        self.assertNotIn("Second line.", md_tr)

        plain_tr = format_plain_text(
            self.records,
            mode="translated",
            include_timestamps=False,
        )
        self.assertEqual(plain_tr, "你好世界。")

        plain = format_plain_text(
            self.records,
            mode="original",
            include_timestamps=False,
        )
        self.assertEqual(plain, "Hello world.\n\nSecond line.")

    def test_format_srt_clamps_untimed_row_before_next_begin_ms(self):
        records = [
            SubtitleRecord(
                chunk_id=1,
                timestamp="14:00:00",
                original="First.",
                translated="第一句。",
                begin_ms=0,
                end_ms=2000,
            ),
            SubtitleRecord(
                chunk_id=2,
                timestamp="14:00:02",
                original="Half-spoken interim",
                translated="",
                begin_ms=None,
                end_ms=None,
            ),
            SubtitleRecord(
                chunk_id=3,
                timestamp="14:00:03",
                original="After reconnect.",
                translated="重连后。",
                begin_ms=3200,
                end_ms=5000,
            ),
        ]
        srt = format_srt(records, mode="original")
        self.assertIn("00:00:02,000 --> 00:00:03,200\nHalf-spoken interim", srt)
        self.assertIn("00:00:03,200 --> 00:00:05,000\nAfter reconnect.", srt)


class FakeAudioSource:
    def __init__(self, frames_by_call=None):
        self.frames_by_call = list(frames_by_call or [[]])
        self.last_error = None
        self.stops = 0

    def generator(self):
        frames = (
            self.frames_by_call.pop(0)
            if self.frames_by_call
            else []
        )
        for frame in frames:
            yield frame

    def stop(self):
        self.stops += 1


class FunASRRealtimeRuntimeTests(unittest.TestCase):
    def _make_pipeline(self, audio=None):
        events_log = {
            "text": [],
            "live": [],
            "status": [],
            "error": [],
            "timings": [],
        }
        events = SimpleNamespace(
            on_text=lambda cid, orig, trans: events_log["text"].append(
                (cid, orig, trans)
            ),
            on_live_text=lambda cid, conf, pend: events_log["live"].append(
                (cid, conf, pend)
            ),
            on_status=lambda msg, timeout: events_log["status"].append(
                (msg, timeout)
            ),
            on_error=lambda msg: events_log["error"].append(msg),
        )
        settings = make_settings(
            funasr_realtime_api_key="sk-test",
            funasr_realtime_model="qwen-audio-3.1-asr-flash-streaming",
            sample_rate=16000,
        )
        pipeline = SimpleNamespace(
            settings=settings,
            audio=audio or FakeAudioSource(),
            events=events,
            running=True,
            translation_enabled=False,
            translator=None,
            _pause_evt=threading.Event(),
            _signal_sentence_timing=lambda cid, b, e: events_log[
                "timings"
            ].append((cid, b, e)),
        )
        return pipeline, events_log

    def test_sentence_stash_and_consecutive_identical_sentences(self):
        done_evt = threading.Event()
        audio = FakeAudioSource(
            frames_by_call=[
                (
                    done_evt.wait(timeout=2.0) and []
                    for _ in range(1)
                )
            ]
        )
        pipeline, log = self._make_pipeline(audio=audio)

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_open = on_open
                self.on_message = on_message
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=True)

            def send(self, _data, opcode=None):
                pass

            def close(self):
                self.sock.connected = False

            def run_forever(self, **_kwargs):
                self.on_open(self)
                self.on_message(
                    self,
                    json.dumps(
                        {"header": {"event": "task-started", "task_id": "t1"}}
                    ),
                )
                self.on_message(
                    self,
                    json.dumps(
                        {
                            "header": {"event": "result-generated"},
                            "payload": {
                                "output": {
                                    "sentence": {
                                        "sentence_id": 1,
                                        "text": "Thank you.",
                                        "begin_time": 100,
                                        "end_time": 800,
                                        "sentence_end": True,
                                    }
                                }
                            },
                        }
                    ),
                )
                self.on_message(
                    self,
                    json.dumps(
                        {
                            "header": {"event": "result-generated"},
                            "payload": {
                                "output": {
                                    "sentence": {
                                        "sentence_id": 2,
                                        "text": "Thank you.",
                                        "begin_time": 1000,
                                        "end_time": 1700,
                                        "sentence_end": True,
                                        "stash": {"text": "Next sentence"},
                                    }
                                }
                            },
                        }
                    ),
                )
                pipeline.running = False
                done_evt.set()
                self.on_message(
                    self,
                    json.dumps({"header": {"event": "task-finished"}}),
                )
                self.on_close(self, 1000, "normal")

        with patch("websocket.WebSocketApp", FakeWS):
            run_funasr_realtime(pipeline)

        self.assertEqual(
            log["text"],
            [(1, "Thank you.", ""), (2, "Thank you.", "")],
        )
        self.assertIn((3, "", "Next sentence"), log["live"])

    def test_finish_task_delivers_final_sentence_after_stop(self):
        stop_ready = threading.Event()

        class StoppingAudio(FakeAudioSource):
            def generator(self):
                stop_ready.wait(timeout=2.0)
                pipeline.running = False
                yield from ()

        pipeline, log = self._make_pipeline(audio=StoppingAudio())

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_open = on_open
                self.on_message = on_message
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=True)
                self.finish_sent = threading.Event()

            def send(self, data, opcode=None):
                if isinstance(data, str) and '"finish-task"' in data:
                    self.finish_sent.set()

            def close(self):
                self.sock.connected = False

            def run_forever(self, **_kwargs):
                self.on_open(self)
                self.on_message(
                    self,
                    json.dumps(
                        {"header": {"event": "task-started", "task_id": "t1"}}
                    ),
                )
                stop_ready.set()
                self.finish_sent.wait(timeout=2.0)
                self.on_message(
                    self,
                    json.dumps(
                        {
                            "header": {"event": "result-generated"},
                            "payload": {
                                "output": {
                                    "sentence": {
                                        "sentence_id": 1,
                                        "text": "Final trailing words.",
                                        "begin_time": 0,
                                        "end_time": 1200,
                                        "sentence_end": True,
                                    }
                                }
                            },
                        }
                    ),
                )
                self.on_message(
                    self,
                    json.dumps({"header": {"event": "task-finished"}}),
                )
                self.on_close(self, 1000, "done")

        with patch("websocket.WebSocketApp", FakeWS):
            run_funasr_realtime(pipeline)

        self.assertEqual(log["text"], [(1, "Final trailing words.", "")])

    def test_reconnect_accumulates_timeline_offset(self):
        session_num = {"count": 0}
        gates = [threading.Event(), threading.Event()]

        class TwoSessionAudio(FakeAudioSource):
            def generator(self):
                idx = session_num["count"] - 1
                gates[idx].wait(timeout=2.0)
                yield from ()

        pipeline, log = self._make_pipeline(audio=TwoSessionAudio())

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_open = on_open
                self.on_message = on_message
                self.on_error = on_error
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=True)

            def send(self, _data, opcode=None):
                pass

            def close(self):
                self.sock.connected = False

            def run_forever(self, **_kwargs):
                session_num["count"] += 1
                idx = session_num["count"]
                self.on_open(self)
                self.on_message(
                    self,
                    json.dumps({"header": {"event": "task-started"}}),
                )
                if idx == 1:
                    self.on_message(
                        self,
                        json.dumps(
                            {
                                "header": {"event": "result-generated"},
                                "payload": {
                                    "output": {
                                        "sentence": {
                                            "sentence_id": 1,
                                            "text": "First session.",
                                            "begin_time": 1000,
                                            "end_time": 3500,
                                            "sentence_end": True,
                                        }
                                    }
                                },
                            }
                        ),
                    )
                    self.on_error(self, ConnectionResetError("dropped"))
                    gates[0].set()
                    self.on_close(self, 1006, "reset")
                else:
                    self.on_message(
                        self,
                        json.dumps(
                            {
                                "header": {"event": "result-generated"},
                                "payload": {
                                    "output": {
                                        "sentence": {
                                            "sentence_id": 1,
                                            "text": "Second session.",
                                            "begin_time": 200,
                                            "end_time": 1500,
                                            "sentence_end": True,
                                        }
                                    }
                                },
                            }
                        ),
                    )
                    pipeline.running = False
                    gates[1].set()
                    self.on_message(
                        self,
                        json.dumps({"header": {"event": "task-finished"}}),
                    )
                    self.on_close(self, 1000, "done")

        with (
            patch("websocket.WebSocketApp", FakeWS),
            patch("asr.funasr_realtime.time.sleep"),
        ):
            run_funasr_realtime(pipeline)

        self.assertEqual(
            log["timings"],
            [(1, 1000, 3500), (2, 3700, 5000)],
        )

    def test_reconnect_accumulates_sent_audio_duration_through_silence(self):
        import numpy as np

        session_num = {"count": 0}
        sent_silence = threading.Event()
        gates = [threading.Event(), threading.Event()]

        class SilentAudio(FakeAudioSource):
            def generator(self):
                idx = session_num["count"] - 1
                if idx == 0:
                    # Send 10 seconds of audio at 16kHz (160,000 samples)
                    yield np.zeros(160000, dtype=np.float32)
                    sent_silence.set()
                gates[idx].wait(timeout=2.0)
                yield from ()

        pipeline, log = self._make_pipeline(audio=SilentAudio())

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_open = on_open
                self.on_message = on_message
                self.on_error = on_error
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=True)

            def send(self, _data, opcode=None):
                pass

            def close(self):
                self.sock.connected = False

            def run_forever(self, **_kwargs):
                session_num["count"] += 1
                idx = session_num["count"]
                self.on_open(self)
                self.on_message(
                    self,
                    json.dumps({"header": {"event": "task-started"}}),
                )
                if idx == 1:
                    self.on_message(
                        self,
                        json.dumps(
                            {
                                "header": {"event": "result-generated"},
                                "payload": {
                                    "output": {
                                        "sentence": {
                                            "sentence_id": 1,
                                            "text": "Early speech.",
                                            "begin_time": 1000,
                                            "end_time": 3500,
                                            "sentence_end": True,
                                        }
                                    }
                                },
                            }
                        ),
                    )
                    sent_silence.wait(timeout=2.0)
                    self.on_error(self, ConnectionResetError("dropped"))
                    gates[0].set()
                    self.on_close(self, 1006, "reset")
                else:
                    self.on_message(
                        self,
                        json.dumps(
                            {
                                "header": {"event": "result-generated"},
                                "payload": {
                                    "output": {
                                        "sentence": {
                                            "sentence_id": 1,
                                            "text": "After silence.",
                                            "begin_time": 200,
                                            "end_time": 1500,
                                            "sentence_end": True,
                                        }
                                    }
                                },
                            }
                        ),
                    )
                    pipeline.running = False
                    gates[1].set()
                    self.on_message(
                        self,
                        json.dumps({"header": {"event": "task-finished"}}),
                    )
                    self.on_close(self, 1000, "done")

        with (
            patch("websocket.WebSocketApp", FakeWS),
            patch("asr.funasr_realtime.time.sleep"),
        ):
            run_funasr_realtime(pipeline)

        self.assertEqual(
            log["timings"],
            [(1, 1000, 3500), (2, 10200, 11500)],
        )

    def test_fatal_401_wakes_startup_wait_immediately(self):
        pipeline, log = self._make_pipeline()

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_error = on_error
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=False)

            def close(self):
                pass

            def run_forever(self, **_kwargs):
                self.on_error(
                    self,
                    RuntimeError("Handshake status 401 Unauthorized"),
                )
                self.on_close(self, None, "")

        started = time.monotonic()
        with patch("websocket.WebSocketApp", FakeWS):
            run_funasr_realtime(pipeline)
        elapsed = time.monotonic() - started

        self.assertLess(elapsed, 1.0)
        self.assertFalse(pipeline.running)
        self.assertTrue(any("401" in msg for msg in log["error"]))
        self.assertFalse(any("Timed out" in msg for msg in log["error"]))

    def test_pause_clears_buffered_audio_and_rejects_paused_samples(self):
        import queue
        import numpy as np
        from core.audio_capture import AudioCapture

        capture = AudioCapture(sample_rate=16000, step_size=0.2)
        capture._frames = queue.Queue(maxsize=16)
        capture._pending = np.ones(1000, dtype=np.float32)
        capture._enqueue_frame(np.ones(capture._block_size, dtype=np.float32))

        capture.set_paused(True)
        self.assertEqual(capture._pending.size, 0)
        self.assertTrue(capture._frames.empty())

        capture.set_paused(False)
        self.assertEqual(capture._pending.size, 0)
        self.assertTrue(capture._frames.empty())

    def test_disconnect_during_silence_wakes_audio_and_counts_reconnect_from_one(self):
        import queue

        generator_entered = threading.Event()

        class BlockingSilentAudio:
            def __init__(self):
                self.last_error = None
                self.stops = 0
                self._q = queue.Queue()

            def generator(self):
                self._q = queue.Queue()
                generator_entered.set()
                item = self._q.get(timeout=3.0)
                if item is not None:
                    yield item

            def stop(self):
                self.stops += 1
                self._q.put_nowait(None)

        audio = BlockingSilentAudio()
        pipeline, log = self._make_pipeline(audio=audio)
        attempt_counter = {"n": 0}
        run_forever_kwargs = []

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_open = on_open
                self.on_message = on_message
                self.on_error = on_error
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=True)

            def send(self, _data, opcode=None):
                pass

            def close(self):
                self.sock.connected = False

            def run_forever(self, **kwargs):
                run_forever_kwargs.append(kwargs)
                attempt_counter["n"] += 1
                idx = attempt_counter["n"]
                self.on_open(self)
                self.on_message(
                    self,
                    json.dumps({"header": {"event": "task-started"}}),
                )
                if idx == 1:
                    # Wait until audio generator is actively blocked with zero frames
                    generator_entered.wait(timeout=2.0)
                    self.on_message(
                        self,
                        json.dumps(
                            {
                                "header": {"event": "result-generated"},
                                "payload": {
                                    "output": {
                                        "sentence": {
                                            "sentence_id": 1,
                                            "text": "Half sentence",
                                            "begin_time": 30000,
                                            "sentence_end": False,
                                        }
                                    }
                                },
                            }
                        ),
                    )
                    self.on_error(self, ConnectionResetError("silent drop"))
                    self.on_close(self, 1006, "reset")
                else:
                    pipeline.running = False
                    self.on_message(
                        self,
                        json.dumps({"header": {"event": "task-finished"}}),
                    )
                    self.on_close(self, 1000, "done")

        started = time.monotonic()
        with (
            patch("websocket.WebSocketApp", FakeWS),
            patch("asr.funasr_realtime.time.sleep"),
        ):
            run_funasr_realtime(pipeline)
        elapsed = time.monotonic() - started

        self.assertLess(elapsed, 1.0)
        self.assertEqual(attempt_counter["n"], 2)
        self.assertGreaterEqual(audio.stops, 1)
        self.assertIn(
            ("Connection lost, reconnecting (1/6)…", 0),
            log["status"],
        )
        # Interim sentence emitted its begin_time before reconnect preserved it
        self.assertIn((1, 30000, None), log["timings"])
        self.assertEqual(run_forever_kwargs[0].get("http_proxy_timeout"), 8.0)

    def test_paused_idle_disconnect_with_zero_audio_adds_no_phantom_offset(self):
        audio = FakeAudioSource(frames_by_call=[[], []])
        pipeline, log = self._make_pipeline(audio=audio)
        pipeline._pause_evt.set()
        attempt_counter = {"n": 0}

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_open = on_open
                self.on_message = on_message
                self.on_error = on_error
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=True)

            def send(self, _data, opcode=None):
                pass

            def close(self):
                self.sock.connected = False

            def run_forever(self, **_kwargs):
                attempt_counter["n"] += 1
                self.on_open(self)
                self.on_message(
                    self,
                    json.dumps({"header": {"event": "task-started"}}),
                )
                if attempt_counter["n"] == 1:
                    # Simulate idle disconnect while paused before any audio was sent
                    self.on_error(self, ConnectionResetError("idle timeout"))
                    self.on_close(self, 1006, "idle")
                    pipeline._pause_evt.clear()
                else:
                    self.on_message(
                        self,
                        json.dumps(
                            {
                                "header": {"event": "result-generated"},
                                "payload": {
                                    "output": {
                                        "sentence": {
                                            "sentence_id": 1,
                                            "text": "First after resume.",
                                            "begin_time": 500,
                                            "end_time": 1200,
                                            "sentence_end": True,
                                        }
                                    }
                                },
                            }
                        ),
                    )
                    pipeline.running = False
                    self.on_message(
                        self,
                        json.dumps({"header": {"event": "task-finished"}}),
                    )
                    self.on_close(self, 1000, "done")

        fake_times = iter([1000.0, 1030.0, 1030.0, 1031.0, 1032.0])
        with (
            patch("websocket.WebSocketApp", FakeWS),
            patch(
                "asr.funasr_realtime.time.time",
                side_effect=lambda: next(fake_times, 1032.0),
            ),
        ):
            run_funasr_realtime(pipeline)

        # Must start at 500ms, not 30500ms
        self.assertEqual(log["timings"], [(1, 500, 1200)])

    def test_stop_interrupts_reconnect_backoff_immediately(self):
        pipeline, _log = self._make_pipeline()
        pipeline._stop_evt = threading.Event()

        class FakeWS:
            def __init__(
                self,
                _url,
                header=None,
                on_open=None,
                on_message=None,
                on_error=None,
                on_close=None,
            ):
                self.on_error = on_error
                self.on_close = on_close
                self.sock = SimpleNamespace(connected=False)

            def close(self):
                pass

            def run_forever(self, **_kwargs):
                self.on_error(self, ConnectionResetError("transient"))
                self.on_close(self, 1006, "reset")

        def trigger_stop():
            time.sleep(0.05)
            pipeline.running = False
            pipeline._stop_evt.set()

        stopper = threading.Thread(target=trigger_stop, daemon=True)
        stopper.start()
        started = time.monotonic()
        with patch("websocket.WebSocketApp", FakeWS):
            run_funasr_realtime(pipeline)
        elapsed = time.monotonic() - started
        stopper.join(timeout=1.0)

        self.assertLess(elapsed, 0.4)


if __name__ == "__main__":
    unittest.main()
