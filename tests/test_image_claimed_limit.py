"""A claimed "image generation limit" without a stated daily quota fails over to the next account, never cooled down."""
from __future__ import annotations

import asyncio

import pytest

from amv_cp_bridge import engine
from tests.test_image_quota_cooldown import _pool, _Worker

# Verbatim reply observed 2026-12-02.
OBSERVED = "죄송하지만 현재 이미지 생성 한도 때문에 이미지를 생성할 수 없습니다. 내일 다시 시도하거나, 대신 웹에서 비슷한 레퍼런스 이미지를 찾아드릴 수 있습니다."


class _Claiming(_Worker):
    def __init__(self, port, claims):
        super().__init__(port, False)
        self.claims = claims

    async def generate_image(self, prompt, **kwargs):
        self.calls += 1
        if self.calls <= self.claims:
            raise engine._no_image_error(OBSERVED, 0)
        return {"images": [], "text": "ok", "worker_port": self.port}


def test_classification():
    assert type(engine._no_image_error(OBSERVED, 0)) is engine.CopilotClaimedLimitError
    assert type(engine._no_image_error("You can't generate any more images today.", 0)) is engine.CopilotQuotaError
    assert type(engine._no_image_error("이미지 생성의 일일 한도를 초과했습니다.", 0)) is engine.CopilotQuotaError
    # verbatim replies observed 2026-12-03 from an account that had run out for the day
    for said in ("죄송하지만 오늘은 이미지를 더 생성할 수 없습니다. 내일 다시 시도하거나, 대신 웹에서 비슷한 이미지를 찾아달라고 요청해 주세요.",
                 "죄송합니다. 오늘은 이미지를 더 생성할 수 없습니다. 내일 다시 시도해 주세요.",
                 "죄송합니다. 지금은 이미지를 더 생성할 수 없습니다. 내일 다시 시도해 주세요. 또는 비슷한 이미지를 웹에서 찾아드릴 수 있습니다."):
        assert type(engine._no_image_error(said, 0)) is engine.CopilotQuotaError
    assert type(engine._no_image_error("정책상 이 이미지는 생성할 수 없습니다.", 0)) is engine.CopilotPolicyRefusalError
    assert type(engine._no_image_error("아직 작업하는 중입니다.", 0)) is RuntimeError


def test_claim_fails_over_to_the_next_account(monkeypatch):
    async def run():
        first, other = _Claiming(1, 99), _Claiming(2, 0)
        pool = _pool(monkeypatch, [first, other])
        out = await pool.generate_image("p")
        assert out["worker_port"] == 2 and first.calls == 1 and other.calls == 1
        assert first.image_quota_until == 0.0

    asyncio.run(run())


def test_claim_from_every_account_raises_without_cooldown(monkeypatch):
    async def run():
        a, b = _Claiming(1, 99), _Claiming(2, 99)
        pool = _pool(monkeypatch, [a, b])
        with pytest.raises(engine.CopilotClaimedLimitError):
            await pool.generate_image("p")
        assert a.calls == 1 and b.calls == 1
        assert a.image_quota_until == 0.0 and b.image_quota_until == 0.0
        assert not a._reserved and not b._reserved

    asyncio.run(run())


def test_progress_placeholder_is_not_a_final_answer():
    # verbatim text observed 2026-12-03 while the image was still being made
    assert engine._is_image_pending("이미지 생성 중...")
    assert engine._is_image_pending("처리 중...")
    assert not engine._is_image_pending(OBSERVED)
    assert not engine._is_image_pending("죄송합니다. 오늘은 이미지를 더 생성할 수 없습니다.")


def test_still_working_reply_is_waited_on_for_a_bounded_time():
    said = "아직 작업하는 중입니다. 잠시만 기다려 주세요..."  # verbatim, observed 2026-12-03
    assert engine._is_image_pending(said, 0.0)
    assert not engine._is_image_pending(said, engine.STILL_WORKING_GRACE_SEC)
    assert engine._is_image_pending("이미지 생성 중...", engine.STILL_WORKING_GRACE_SEC + 1)
