"""A prompt is never sent when a requested attachment is missing or cannot be attached."""
from __future__ import annotations

import asyncio

import pytest

from amv_cp_bridge import engine


class _Page:
    def __init__(self, fail: bool):
        self.fail, self.attached = fail, []

    def locator(self, _sel):
        class _L:
            async def count(self):
                return 1

        return _L()

    async def set_input_files(self, _sel, files, timeout=0):
        if self.fail:
            raise RuntimeError("Non-multiple file input can only accept single file")
        self.attached = files


def _worker():
    w = engine.CopilotWorker.__new__(engine.CopilotWorker)
    w.name = "t"
    return w


def test_missing_file_is_an_error(tmp_path):
    ok = tmp_path / "a.jpg"
    ok.write_bytes(b"x")
    page = _Page(False)
    with pytest.raises(engine.CopilotAttachmentError):
        asyncio.run(_worker()._attach_files(page, [str(ok), str(tmp_path / "gone.jpg")]))
    assert page.attached == []


def test_failed_upload_is_an_error(tmp_path):
    ok = tmp_path / "a.jpg"
    ok.write_bytes(b"x")
    with pytest.raises(engine.CopilotAttachmentError, match="AMU_ERR_ATTACHMENT"):
        asyncio.run(_worker()._attach_files(_Page(True), [str(ok)]))


class _Chips:
    """Composer with file chips; `uploading` keeps the upload progress bar visible."""

    def __init__(self, labels, uploading=False):
        self.labels, self.uploading = list(labels), uploading

    def locator(self, selector):
        page = self

        class _L:
            def __init__(self, index=None):
                self.index = index

            async def count(self):
                if selector == engine.UPLOAD_BUSY_SELECTOR:
                    return int(page.uploading)
                if selector == engine.ATTACHMENT_REMOVE_SELECTOR:
                    return len(page.labels)
                return 1

            def nth(self, index):
                return _L(index)

            async def get_attribute(self, _name):
                return page.labels[self.index]

            async def click(self, timeout=0):
                del page.labels[self.index]

        return _L()

    async def set_input_files(self, _sel, files, timeout=0):
        self.labels.append("new.jpg 제거")


def test_leftover_attachments_are_removed_and_other_buttons_kept():
    page = _Chips(["upload_1.jpg 제거", "Remove suggestion", "Remove upload_2.png"])
    asyncio.run(_worker()._clear_attachments(page))
    assert page.labels == ["Remove suggestion"]


def test_upload_that_never_finishes_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "UPLOAD_TIMEOUT_SEC", 0.0)

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(engine.asyncio, "sleep", no_sleep)
    ok = tmp_path / "a.jpg"
    ok.write_bytes(b"x")
    page = _Chips([], uploading=True)
    with pytest.raises(engine.CopilotAttachmentError, match="AMU_ERR_ATTACHMENT"):
        asyncio.run(_worker()._attach_files(page, [str(ok)]))
    assert page.labels == []
