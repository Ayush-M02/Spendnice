"""Jobs queued the way the API does it and run by a real worker."""

from collections.abc import AsyncIterator

import procrastinate
import pytest
from tests.support import APP_ORIGIN, TEST_KEY_RING, FakeMailer, ReadLogs, no_storage

from spendnice.core import tasks
from spendnice.core.config import Settings
from spendnice.core.db import Database
from spendnice.core.errors import (
    ConflictError,
    ErrorCode,
    ExternalServiceError,
)
from spendnice.core.request_context import log_context
from spendnice.core.tasks import TaskArgs, TaskQueue, TaskResources, task_with_context
from spendnice.worker.factory import build_task_app
from spendnice.worker.periodic import NoArgs, purge_rate_limits


class Args(TaskArgs):
    behaviour: str


failures: list[tuple[str, ErrorCode]] = []


async def record_failure(args: Args, _: TaskResources, code: ErrorCode) -> None:
    failures.append((args.behaviour, code))


@task_with_context("tests.behave", Args, on_failure=record_failure)
async def behave(args: Args, _: TaskResources) -> None:
    match args.behaviour:
        case "conflict":
            raise ConflictError("already done")
        case "crash":
            raise RuntimeError("bug")
        case "flaky":
            raise ExternalServiceError("storage down")


def resources(database: Database) -> TaskResources:
    return TaskResources(
        database.session_factory, FakeMailer(), APP_ORIGIN, TEST_KEY_RING, no_storage
    )


@pytest.fixture
async def worker(settings: Settings, database: Database) -> AsyncIterator[procrastinate.App]:
    failures.clear()
    app = build_task_app(settings, resources(database))
    async with app.open_async():
        yield app
        await app.connector.execute_query_async("DELETE FROM procrastinate_jobs")


async def run_jobs(app: procrastinate.App) -> None:
    await app.run_worker_async(wait=False, install_signal_handlers=False, listen_notify=False)


async def remaining_jobs(app: procrastinate.App) -> list[procrastinate.jobs.Job]:
    return list(await app.job_manager.list_jobs_async())


async def test_job_runs_with_the_request_that_queued_it_and_is_deleted(
    worker: procrastinate.App, log_lines: ReadLogs
) -> None:
    with log_context(request_id="req-12345", user_id="user-1"):
        job_id = await TaskQueue(worker).defer(behave, Args(behaviour="fine"))
    log_lines()
    await run_jobs(worker)
    lines = [line for line in log_lines() if line.get("task") == "tests.behave"]
    assert [line["event"] for line in lines] == ["task.started", "task.completed"]
    for line in lines:
        assert (line["request_id"], line["user_id"], line["job_id"]) == (
            "req-12345",
            "user-1",
            job_id,
        )
    assert await remaining_jobs(worker) == []
    assert failures == []


@pytest.mark.parametrize(
    ("behaviour", "code", "event"),
    [
        ("conflict", ErrorCode.CONFLICT, "task.rejected"),
        ("crash", ErrorCode.INTERNAL, "task.failed"),
    ],
)
async def test_final_failures_are_recorded_and_not_retried(
    worker: procrastinate.App, log_lines: ReadLogs, behaviour: str, code: ErrorCode, event: str
) -> None:
    await TaskQueue(worker).defer(behave, Args(behaviour=behaviour))
    await run_jobs(worker)
    assert failures == [(behaviour, code)]
    assert event in [line["event"] for line in log_lines()]
    assert await remaining_jobs(worker) == []


async def test_external_failures_are_rescheduled_then_given_up(
    worker: procrastinate.App, database: Database
) -> None:
    await TaskQueue(worker).defer(behave, Args(behaviour="flaky"))
    await run_jobs(worker)
    (job,) = await remaining_jobs(worker)
    assert (job.status, job.attempts) == ("todo", 1)
    assert job.scheduled_at is not None
    assert failures == []

    await behave.run({"behaviour": "flaky"}, resources(database), attempts=tasks.MAX_RETRIES)
    assert failures == [("flaky", ErrorCode.EXTERNAL_SERVICE)]


async def test_arguments_are_validated_and_stay_out_of_the_logs(
    worker: procrastinate.App, log_lines: ReadLogs
) -> None:
    await worker.configure_task("tests.behave").defer_async(args={"unexpected": "leak"})
    await run_jobs(worker)
    lines = log_lines()
    assert "leak" not in str(lines)
    assert "procrastinate.job_error" in [line["event"] for line in lines]


async def test_the_api_cannot_run_jobs(settings: Settings, worker: procrastinate.App) -> None:
    api_side = build_task_app(settings)
    async with api_side.open_async():
        await TaskQueue(api_side).defer(behave, Args(behaviour="fine"))
        await run_jobs(api_side)
    assert await remaining_jobs(worker) == []


async def test_purge_task_runs(worker: procrastinate.App, log_lines: ReadLogs) -> None:
    await TaskQueue(worker).defer(purge_rate_limits, NoArgs())
    await run_jobs(worker)
    assert "rate_limits.purged" in [line["event"] for line in log_lines()]


def test_task_names_are_unique() -> None:
    with pytest.raises(ValueError, match="already registered"):
        task_with_context("tests.behave", Args)(behave.handler)
