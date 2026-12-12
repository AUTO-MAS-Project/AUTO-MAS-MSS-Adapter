"""恢复期间，只有写入退出后才能将运行预约交回项目服务。"""

import asyncio
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from maafw_adapter_kit.services import PROJECT_RUN_RELEASE, PROJECT_RUN_RESERVE, Reply

from mss_adapter import restore


@pytest.mark.asyncio
async def test_repeated_cancel_does_not_release_project_before_restore_finishes(
    monkeypatch, tmp_path
):
    started, finish = Event(), Event()
    order = []
    ctx = SimpleNamespace(script_id=str(uuid4()))

    async def call(operation, request):
        if operation == PROJECT_RUN_RESERVE:
            assert request == {"script_id": ctx.script_id}
            return Reply(ok=True, data={"key": "reservation"})
        assert operation == PROJECT_RUN_RELEASE
        assert request == {"key": "reservation"}
        order.append("release")
        return Reply(ok=True)

    def write_backup(script_id, root, timestamp):
        assert (script_id, root, timestamp) == (ctx.script_id, tmp_path, "day1")
        started.set()
        assert finish.wait(5)
        order.append("written")

    monkeypatch.setattr(restore, "view_dir", lambda uid: tmp_path)
    monkeypatch.setattr(restore, "client", lambda label: SimpleNamespace(call=call))
    monkeypatch.setattr(restore, "restore_native_backup", write_backup)
    task = asyncio.create_task(restore._restore_native(ctx, "day1"))
    try:
        assert await asyncio.to_thread(started.wait, 5)
        for _ in range(2):
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
            assert not order
    finally:
        finish.set()
        await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled()
    assert order == ["written", "release"]
