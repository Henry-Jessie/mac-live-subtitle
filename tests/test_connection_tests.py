import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core.connection_tests import (
    test_funasr_connection,
    test_translation_connection,
)


class ConnectionTests(unittest.TestCase):
    @patch("core.connection_tests.websocket.create_connection")
    def test_funasr_test_uses_configured_proxy(self, create_connection):
        ws = create_connection.return_value
        ws.recv.return_value = json.dumps(
            {"header": {"event": "task-started"}, "payload": {}}
        )

        result = test_funasr_connection(
            "wss://example.test/asr",
            "secret",
            proxy_url="http://proxy-user:proxy-pass@127.0.0.1:7890",
            model="qwen-audio-3.1-asr-flash-streaming",
        )

        self.assertEqual(result, "Connected (qwen-audio-3.1-asr-flash-streaming)")
        create_connection.assert_called_once_with(
            "wss://example.test/asr",
            header=["Authorization: Bearer secret"],
            timeout=10,
            http_proxy_host="127.0.0.1",
            http_proxy_port=7890,
            http_no_proxy=["__mac_live_subtitle_no_bypass__"],
            proxy_type="http",
            http_proxy_auth=("proxy-user", "proxy-pass"),
        )
        sent_run_task = json.loads(ws.send.call_args_list[0].args[0])
        self.assertEqual(sent_run_task["header"]["action"], "run-task")
        self.assertEqual(
            sent_run_task["payload"]["model"],
            "qwen-audio-3.1-asr-flash-streaming",
        )
        sent_finish = json.loads(ws.send.call_args_list[1].args[0])
        self.assertEqual(sent_finish["header"]["action"], "finish-task")
        ws.close.assert_called_once_with()

    @patch("core.connection_tests.websocket.create_connection")
    def test_funasr_test_raises_on_task_failed(self, create_connection):
        ws = create_connection.return_value
        ws.recv.return_value = json.dumps(
            {
                "header": {
                    "event": "task-failed",
                    "error_code": "ModelNotFound",
                    "error_message": "Unknown model",
                },
                "payload": {},
            }
        )

        with self.assertRaisesRegex(RuntimeError, "ModelNotFound: Unknown model"):
            test_funasr_connection(
                "wss://example.test/asr",
                "secret",
                model="bad-model",
            )
        ws.close.assert_called_once_with()

    @patch("core.connection_tests.OpenAI")
    @patch("core.connection_tests.httpx.Client")
    def test_translation_test_uses_runtime_thinking_settings(
        self,
        http_client_class,
        openai_class,
    ):
        response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="你好")
                )
            ]
        )
        openai_class.return_value.chat.completions.create.return_value = (
            response
        )
        extra_body = {"custom": "value"}

        result = test_translation_connection(
            base_url="https://api.example.test/v1",
            api_key="secret",
            model="test-model",
            target_lang="Chinese",
            extra_body=extra_body,
            thinking=False,
            proxy_url="http://127.0.0.1:7890",
        )

        self.assertEqual(result, "你好")
        request = (
            openai_class.return_value.chat.completions.create.call_args.kwargs
        )
        self.assertEqual(request["max_tokens"], 500)
        self.assertEqual(
            request["extra_body"],
            {
                "custom": "value",
                "thinking": {"type": "disabled"},
            },
        )
        self.assertEqual(extra_body, {"custom": "value"})
        http_client_class.assert_called_once_with(
            timeout=10,
            verify=True,
            proxy="http://127.0.0.1:7890",
            trust_env=False,
        )
        http_client_class.return_value.close.assert_called_once_with()

    @patch("core.connection_tests.OpenAI")
    @patch("core.connection_tests.httpx.Client")
    def test_translation_test_omits_default_thinking(
        self,
        _http_client_class,
        openai_class,
    ):
        openai_class.return_value.chat.completions.create.return_value = (
            SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="你好")
                    )
                ]
            )
        )

        test_translation_connection(
            base_url="https://api.example.test/v1",
            api_key="secret",
            model="test-model",
            target_lang="Chinese",
            extra_body=None,
            thinking=None,
        )

        request = (
            openai_class.return_value.chat.completions.create.call_args.kwargs
        )
        self.assertNotIn("extra_body", request)


if __name__ == "__main__":
    unittest.main()
