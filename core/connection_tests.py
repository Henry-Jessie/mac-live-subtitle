import json
import re
import time
import uuid

import httpx
import websocket
from openai import OpenAI

from core.proxy import normalize_http_proxy, websocket_proxy_options
from core.urls import is_local_url


def test_funasr_connection(
    url: str,
    api_key: str,
    proxy_url: str | None = None,
    *,
    model: str = "fun-asr-realtime",
    sample_rate: int = 16000,
) -> str:
    connection = websocket.create_connection(
        url,
        header=[f"Authorization: Bearer {api_key}"],
        timeout=10,
        **websocket_proxy_options(proxy_url),
    )
    task_id = uuid.uuid4().hex
    try:
        connection.send(
            json.dumps(
                {
                    "header": {
                        "action": "run-task",
                        "task_id": task_id,
                        "streaming": "duplex",
                    },
                    "payload": {
                        "task_group": "audio",
                        "task": "asr",
                        "function": "recognition",
                        "model": (model or "fun-asr-realtime").strip(),
                        "parameters": {
                            "format": "pcm",
                            "sample_rate": int(sample_rate),
                        },
                        "input": {},
                    },
                },
                ensure_ascii=False,
            )
        )
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline:
            raw = connection.recv()
            if not raw:
                break
            try:
                data = json.loads(raw)
            except Exception:
                continue
            header = data.get("header") or {}
            event = header.get("event")
            if event == "task-started":
                try:
                    connection.send(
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
                except Exception:
                    pass
                return f"Connected ({model})"
            if event == "task-failed":
                code = (header.get("error_code") or "").strip()
                message = (header.get("error_message") or "").strip()
                detail = f"{code}: {message}" if code and message else (message or code or "task-failed")
                raise RuntimeError(detail)
        raise TimeoutError("Timed out waiting for task-started")
    finally:
        connection.close()


def test_translation_connection(
    *,
    base_url: str | None,
    api_key: str,
    model: str,
    target_lang: str,
    extra_body: dict | None,
    thinking: bool | None,
    proxy_url: str | None = None,
) -> str:
    http_client = httpx.Client(
        timeout=10,
        verify=not is_local_url(base_url),
        proxy=normalize_http_proxy(proxy_url),
        trust_env=False,
    )
    try:
        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            http_client=http_client,
        )
        request_extra_body = dict(extra_body) if extra_body else {}
        if thinking is not None:
            request_extra_body["thinking"] = {
                "type": "enabled" if thinking else "disabled"
            }
        create_kwargs = {
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Translate the user text into "
                        f"{target_lang}. Output only the translation."
                    ),
                },
                {
                    "role": "user",
                    "content": "Hello. This is a translation test.",
                },
            ],
            "temperature": 0,
            "max_tokens": 500,
            "timeout": 10.0,
        }
        if request_extra_body:
            create_kwargs["extra_body"] = request_extra_body
        response = client.chat.completions.create(**create_kwargs)
        text = (response.choices[0].message.content or "").strip()
        text = re.sub(
            r"<think>.*?</think>",
            "",
            text,
            flags=re.DOTALL,
        ).strip()
        if not text:
            raise RuntimeError("Empty response")
        return text
    finally:
        http_client.close()
