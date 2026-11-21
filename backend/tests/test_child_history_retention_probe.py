"""Reproduce the SQLite child-history baseline for the retention discussion."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from test_subagent_checkpoint_persistence import (
    _config,
    native_executor,  # noqa: F401 -- registers the fixture in this module
)
from test_subagent_checkpoint_persistence import (
    test_parallel_children_reopen_with_execution_identity as run_parallel_children,
)

from app.gateway.checkpoint_retention import enforce_completed_run_retention, enforce_thread_retention
from deerflow.runtime.checkpointer.async_provider import make_checkpointer


def count_by_namespace(db_path):
    uri = Path(db_path).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        counts = {}
        for table in ("checkpoints", "writes"):
            query = f"SELECT checkpoint_ns, count(*) FROM {table} WHERE thread_id = ? GROUP BY checkpoint_ns"
            counts[table] = dict(db.execute(query, ("history-thread",)))
        return counts


async def checkpoint_keys(saver):
    config = {"configurable": {"thread_id": "history-thread"}}
    return {(entry.config["configurable"]["checkpoint_ns"], entry.checkpoint["id"]) async for entry in saver.alist(config)}


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["full", "delta"])
async def test_retained_child_history(native_executor, tmp_path, mode):  # noqa: F811 -- injected by pytest
    # Two parent turns, two children per turn, deliberately reused provider tool-call ID.
    # The upstream fixture closes both writers, reopens SQLite, and reads each child's tool result.
    await run_parallel_children(native_executor, tmp_path, enabled=True, mode=mode, clone_parent=False)
    config = _config(tmp_path, enabled=True, mode=mode)
    counts = count_by_namespace(config.database.sqlite_path)
    child_namespaces = {ns for ns in counts["checkpoints"] if ns}
    assert len(child_namespaces) == 4
    assert child_namespaces <= counts["writes"].keys()

    async with make_checkpointer(config) as saver:
        before = await checkpoint_keys(saver)
        for name in ("completed_run", "thread_default"):
            if name == "completed_run":
                report = await enforce_completed_run_retention(checkpointer=saver, thread_id="history-thread")
            else:
                report = await enforce_thread_retention(saver, "history-thread")
            assert report.deleted_checkpoint_ids == []
            assert await checkpoint_keys(saver) == before
            assert count_by_namespace(config.database.sqlite_path) == counts

    totals = {table: sum(per_ns[ns] for ns in child_namespaces) for table, per_ns in counts.items()}
    print(json.dumps({"mode": mode, "executions": len(child_namespaces), "child_rows": totals}, sort_keys=True))
