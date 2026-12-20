import unittest

from core.proxy import normalize_http_proxy, websocket_proxy_options


class ProxyTests(unittest.TestCase):
    def test_blank_proxy_means_direct_connection(self):
        self.assertIsNone(normalize_http_proxy("  "))
        self.assertEqual(
            websocket_proxy_options(""),
            {"http_no_proxy": ["*"]},
        )

    def test_websocket_proxy_options_include_encoded_credentials(self):
        self.assertEqual(
            websocket_proxy_options(
                "http://proxy%20user:p%40ss@127.0.0.1:7890"
            ),
            {
                "http_proxy_host": "127.0.0.1",
                "http_proxy_port": 7890,
                "http_no_proxy": ["__mac_live_subtitle_no_bypass__"],
                "proxy_type": "http",
                "http_proxy_auth": ("proxy user", "p@ss"),
            },
        )

    def test_invalid_proxy_urls_are_rejected(self):
        for value in (
            "127.0.0.1:7890",
            "https://127.0.0.1:7890",
            "http://127.0.0.1:not-a-port",
            "http://127.0.0.1:7890/path",
        ):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "Proxy URL"):
                    normalize_http_proxy(value)


if __name__ == "__main__":
    unittest.main()
