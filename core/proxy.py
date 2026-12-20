from urllib.parse import unquote, urlsplit


def normalize_http_proxy(proxy_url: str | None) -> str | None:
    value = (proxy_url or "").strip()
    if not value:
        return None

    try:
        parsed = urlsplit(value)
        parsed.port
    except ValueError as exc:
        raise ValueError(
            "Proxy URL must be an HTTP URL with a valid host and port"
        ) from exc

    if (
        parsed.scheme.lower() != "http"
        or not parsed.hostname
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "Proxy URL must be an HTTP URL with a valid host and port"
        )
    return value


def websocket_proxy_options(proxy_url: str | None) -> dict[str, object]:
    value = normalize_http_proxy(proxy_url)
    if value is None:
        return {"http_no_proxy": ["*"]}

    parsed = urlsplit(value)
    options: dict[str, object] = {
        "http_proxy_host": parsed.hostname,
        "http_proxy_port": parsed.port or 80,
        # Prevent process-level NO_PROXY from bypassing an explicit app proxy.
        "http_no_proxy": ["__mac_live_subtitle_no_bypass__"],
        # WebSocketApp.run_forever forwards its None default to the connector.
        "proxy_type": "http",
    }
    if parsed.username is not None:
        options["http_proxy_auth"] = (
            unquote(parsed.username),
            unquote(parsed.password or ""),
        )
    return options
