"""An account that reports the daily image limit is skipped for later image requests instead of being tried first again."""
from __future__ import annotations

import asyncio

import pytest

from amv_cp_bridge import engine


class _Worker:
    def __init__(self, port, quota):
        self.port, self.name, self.quota = port, f"acct{port}", quota
        self.login_state, self._reserved, self.image_quota_until, self.calls = "ok", False, 0.0, 0

    def is_busy(self):
        return self._reserved

    async def generate_image(self, prompt, **_):
        self.calls += 1
        if self.quota:
            raise engine.CopilotQuotaError("[일일 한도 초과] no more images today")
        return {"images": [], "text": "ok", "worker_port": self.port}


def _pool(monkeypatch, workers):
    pool = engine.CopilotPool.__new__(engine.CopilotPool)
    pool.workers = workers
    pool._queue_lock = asyncio.Lock()
    pool._wait_tickets = engine.deque()
    pool._ticket_seq = engine.itertools.count()
    for name, ret in (("_sync_workers_from_disk", None), ("_mark_running", None), ("_finalize_task", None), ("_finish_counters", None), ("_push", None)):
        monkeypatch.setattr(pool, name, lambda *a, _r=ret, **k: _r, raising=False)
    monkeypatch.setattr(pool, "_enqueue_task", lambda *a, **k: ("t", "p", {}), raising=False)
    monkeypatch.setattr(pool, "_worker_brief", lambda: [], raising=False)
    monkeypatch.setattr(type(pool), "active_count", property(lambda self: 0), raising=False)
    monkeypatch.setattr(type(pool), "queued_count", property(lambda self: 0), raising=False)
    return pool


def test_exhausted_account_is_skipped_afterwards(monkeypatch):
    async def run():
        bad, good = _Worker(1, True), _Worker(2, False)
        pool = _pool(monkeypatch, [bad, good])
        for _ in range(3):
            assert (await pool.generate_image("p"))["worker_port"] == 2
        assert bad.calls == 1 and good.calls == 3

    asyncio.run(run())


def test_all_exhausted_names_the_accounts(monkeypatch):
    async def run():
        a, b = _Worker(1, True), _Worker(2, True)
        pool = _pool(monkeypatch, [a, b])
        with pytest.raises(engine.CopilotQuotaError, match="acct2"):
            await pool.generate_image("p")
        with pytest.raises(engine.CopilotQuotaError, match="모든 Copilot 계정"):
            await pool.generate_image("p")
        assert a.calls == 1 and b.calls == 1

    asyncio.run(run())


def test_hung_job_is_aborted_and_next_account_used(monkeypatch):
    class _Hung(_Worker):
        cleaned = False

        async def generate_image(self, prompt, **_):
            self.calls += 1
            await asyncio.sleep(3600)

        async def cleanup(self):
            self.cleaned = True

    async def run():
        hung, good = _Hung(1, False), _Worker(2, False)
        pool = _pool(monkeypatch, [hung, good])
        monkeypatch.setattr(engine, "IMAGE_WATCHDOG_GRACE_SEC", 0.1)
        out = await asyncio.wait_for(pool.generate_image("p", timeout_sec=0.1), 5)
        assert out["worker_port"] == 2 and hung.cleaned and not hung._reserved

    asyncio.run(run())
