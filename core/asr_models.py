import re
from urllib.parse import urlsplit


DASHSCOPE_REGIONS = ("china", "international")

DASHSCOPE_SHARED_ENDPOINTS = {
    "china": "wss://dashscope.aliyuncs.com/api-ws/v1/inference",
    "international": (
        "wss://dashscope-intl.aliyuncs.com/api-ws/v1/inference"
    ),
}

DASHSCOPE_WORKSPACE_DOMAINS = {
    "china": "cn-beijing.maas.aliyuncs.com",
    "international": "ap-southeast-1.maas.aliyuncs.com",
}

DASHSCOPE_MODEL_PRESETS = (
    "qwen-audio-3.1-asr-flash-streaming",
    "custom",
)

DASHSCOPE_VAD_MODELS = (
    "",
    "far_field_meeting_16k",
    "near_meeting_16k",
)

_WORKSPACE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")


def normalize_workspace_id(workspace_id: str | None) -> str:
    value = (workspace_id or "").strip()
    if not value:
        return ""
    if not _WORKSPACE_ID_RE.match(value):
        raise ValueError(
            "Workspace ID must contain only letters, digits, and hyphens"
        )
    return value


def resolve_dashscope_ws_url(
    region: str,
    workspace_id: str | None = None,
) -> str:
    if region not in DASHSCOPE_SHARED_ENDPOINTS:
        raise ValueError(f"Unsupported DashScope region: {region!r}")
    ws_id = normalize_workspace_id(workspace_id)
    if ws_id:
        domain = DASHSCOPE_WORKSPACE_DOMAINS[region]
        return f"wss://{ws_id}.{domain}/api-ws/v1/inference"
    return DASHSCOPE_SHARED_ENDPOINTS[region]


def parse_dashscope_ws_url(url: str | None) -> tuple[str, str]:
    raw = (url or "").strip()
    if not raw:
        return ("china", "")
    try:
        host = (urlsplit(raw).hostname or "").lower()
    except ValueError:
        return ("china", "")

    if host == "dashscope-intl.aliyuncs.com":
        return ("international", "")
    if host == "dashscope.aliyuncs.com":
        return ("china", "")

    for region, domain in DASHSCOPE_WORKSPACE_DOMAINS.items():
        suffix = f".{domain}"
        if host.endswith(suffix):
            workspace_id = host[: -len(suffix)]
            if workspace_id:
                return (region, workspace_id)
    return ("china", "")


def is_qwen_audio_streaming_model(model: str | None) -> bool:
    name = (model or "").strip().lower()
    return name.startswith("qwen-audio-3.") and "asr" in name


def supports_semantic_punctuation(model: str | None) -> bool:
    return not is_qwen_audio_streaming_model(model)


def supports_vad_model(model: str | None) -> bool:
    name = (model or "").strip().lower()
    return name.startswith("qwen-audio-3.1-asr")
