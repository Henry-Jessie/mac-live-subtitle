import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core.translator import Translator


class TranslatorTests(unittest.TestCase):
    def test_provider_errors_propagate_to_pipeline(self):
        with (
            patch("core.translator.httpx.Client") as http_client_class,
            patch("core.translator.OpenAI") as openai_class,
            patch("core.translator.tiktoken.get_encoding"),
        ):
            translator = Translator(
                api_key="translation-secret",
                base_url="https://api.example.test/v1",
                model="test-model",
                proxy_url="http://127.0.0.1:7890",
            )

        openai_class.return_value.chat.completions.create.side_effect = (
            RuntimeError("provider unavailable")
        )

        with self.assertRaisesRegex(RuntimeError, "provider unavailable"):
            translator.translate("hello")

        self.assertEqual(
            openai_class.call_args.kwargs["max_retries"],
            0,
        )
        http_client_class.assert_called_once_with(
            verify=True,
            proxy="http://127.0.0.1:7890",
            trust_env=False,
        )

    def test_context_can_be_committed_after_scheduler_accepts_result(self):
        response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="你好")
                )
            ]
        )
        with (
            patch("core.translator.httpx.Client"),
            patch("core.translator.OpenAI") as openai_class,
            patch("core.translator.tiktoken.get_encoding") as encoding,
        ):
            encoding.return_value.encode.return_value = [1]
            openai_class.return_value.chat.completions.create.return_value = (
                response
            )
            translator = Translator(
                api_key="translation-secret",
                base_url="https://api.example.test/v1",
                model="test-model",
            )

        translated = translator.translate(
            "hello",
            record_context=False,
        )

        self.assertEqual(translated, "你好")
        self.assertEqual(list(translator._context_window), [])

        translator.commit_translation("hello", translated)

        self.assertEqual(
            list(translator._context_window),
            [("hello", "你好", 1)],
        )

    def test_context_pair_uses_real_newlines_and_custom_prompt(self):
        with (
            patch("core.translator.httpx.Client") as http_client_class,
            patch("core.translator.OpenAI"),
            patch("core.translator.tiktoken.get_encoding"),
        ):
            translator = Translator(
                api_key="translation-secret",
                base_url="https://api.example.test/v1",
                model="test-model",
                custom_prompt="Keep KV Cache in English",
            )

        pair = translator._format_context_pair("hello", "你好")
        self.assertEqual(pair, 'Source: "hello"\nTranslation: "你好"\n')
        self.assertNotIn("\\n", pair)
        self.assertIn("Keep KV Cache in English", translator._translate_system_prompt)
        translator.close()
        http_client_class.return_value.close.assert_called_once_with()

    def test_empty_or_none_content_raises_runtime_error(self):
        for content in (None, "", "   ", "<think>only thoughts</think>"):
            response = SimpleNamespace(
                choices=[
                    SimpleNamespace(message=SimpleNamespace(content=content))
                ]
            )
            with (
                patch("core.translator.httpx.Client"),
                patch("core.translator.OpenAI") as openai_class,
                patch("core.translator.tiktoken.get_encoding"),
            ):
                openai_class.return_value.chat.completions.create.return_value = (
                    response
                )
                translator = Translator(
                    api_key="translation-secret",
                    base_url="https://api.example.test/v1",
                    model="test-model",
                )

            with self.assertRaisesRegex(
                RuntimeError,
                "Empty translation response",
            ):
                translator.translate("hello", record_context=False)

    def test_translate_strips_think_tags_and_uses_non_streaming(self):
        response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="<think>reasoning</think>你好世界"
                    )
                )
            ]
        )
        with (
            patch("core.translator.httpx.Client"),
            patch("core.translator.OpenAI") as openai_class,
            patch("core.translator.tiktoken.get_encoding"),
        ):
            openai_class.return_value.chat.completions.create.return_value = (
                response
            )
            translator = Translator(
                api_key="translation-secret",
                base_url="https://api.example.test/v1",
                model="test-model",
            )

        result = translator.translate("hello world", record_context=False)
        self.assertEqual(result, "你好世界")
        self.assertNotIn(
            "stream",
            openai_class.return_value.chat.completions.create.call_args.kwargs,
        )


if __name__ == "__main__":
    unittest.main()
