"""Regression tests: browser-origin guard and attachment policy on the cp-bridge gateway."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from fastapi.testclient import TestClient

from amv_cp_bridge import gateway


class TestOriginGuard(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(gateway.app)

    def test_foreign_origin_rejected(self) -> None:
        r = self.client.post("/api/purge", headers={"Origin": "https://evil.example"})
        self.assertEqual(r.status_code, 403)

    def test_cross_site_without_origin_rejected(self) -> None:
        r = self.client.get("/api/status", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(r.status_code, 403)

    def test_rebinding_host_rejected(self) -> None:
        r = self.client.get("/health", headers={"Host": "attacker.example:11500"})
        self.assertEqual(r.status_code, 403)

    def test_dashboard_origin_allowed(self) -> None:
        r = self.client.get("/health", headers={"Origin": "http://127.0.0.1:11500", "Host": "127.0.0.1:11500"})
        self.assertEqual(r.status_code, 200)


class TestAttachmentPolicy(unittest.TestCase):
    def test_browser_caller_cannot_attach_local_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "secret.txt"
            f.write_text("x", encoding="utf-8")
            with self.assertRaises(HTTPException) as cm:
                gateway._resolve_media_input(str(f), [], [], allow_local=False)
            self.assertEqual(cm.exception.status_code, 400)

    def test_missing_path_and_bad_data_uri_rejected(self) -> None:
        for bad in ("C:/does/not/exist.png", "data:image/png;base64,@@@", "data:image/png,plain"):
            with self.assertRaises(HTTPException):
                gateway._resolve_media_input(bad, [], [], allow_local=True)

    def test_partial_failure_cleans_temp_files(self) -> None:
        good = "data:image/png;base64,iVBORw0KGgo="
        msgs = [gateway.ChatMessage(role="user", content=[
            {"type": "image_url", "image_url": {"url": good}},
            {"type": "image_url", "image_url": {"url": "C:/does/not/exist.png"}},
        ])]
        before = set(gateway.TEMP_UPLOADS_DIR.iterdir())
        with self.assertRaises(HTTPException):
            gateway.parse_messages_and_files(msgs, "gpt-5.6-sol")
        self.assertEqual(set(gateway.TEMP_UPLOADS_DIR.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
