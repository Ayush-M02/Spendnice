"""Background tasks: validated arguments, log context, and one retry policy.

Declare a task with `@task_with_context`, and queue it with `TaskQueue.defer` after the
database transaction has committed. Jobs travel over psycopg and data over asyncpg, so the
two cannot share a transaction (ERROR_HANDLING_AND_LOGGING.md §4).
"""

import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Annotated, Any

import procrastinate
from fastapi import Depends, Request
from procrastinate.connector import BaseAsyncConnector
from pydantic import BaseModel, ConfigDict

from spendnice.core.crypto import KeyRing
from spendnice.core.db import SessionFactory
from spendnice.core.errors import AppError, ErrorCode, ExternalServiceError
from spendnice.core.logging import get_logger
from spendnice.core.mailer import Mailer
from spendnice.core.request_context import current_request_id, current_user_id, log_context
from spendnice.core.storage import Storage

log = get_logger(__name__)

MAX_RETRIES = 3
RETRY_BACKOFF_SECONDS = 4  # waits 4 s, 16 s, 64 s


class TaskArgs(BaseModel):
    """Base for task arguments. Ids only; secrets must be encrypted first."""

    model_config = ConfigDict(extra="forbid", frozen=True)


@dataclass(frozen=True, slots=True)
class TaskResources:
    """What the worker hands to every task."""

    session_factory: SessionFactory
    mailer: Mailer
    app_origin: str
    key_ring: KeyRing
    # Opens storage for the tasks that need it; most never do.
    open_storage: Callable[[], AbstractAsyncContextManager[Storage]]


type TaskHandler[A: TaskArgs] = Callable[[A, TaskResources], Awaitable[None]]
type FailureHandler[A: TaskArgs] = Callable[[A, TaskResources, ErrorCode], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class TaskDefinition[A: TaskArgs]:
    """A registered task. Build one with `@task_with_context`."""

    name: str
    args_model: type[A]
    handler: TaskHandler[A]
    on_failure: FailureHandler[A] | None
    cron: str | None

    async def run(
        self,
        raw_args: dict[str, Any],  # `Any`: JSON from the jobs table, validated below
        resources: TaskResources,
        *,
        attempts: int,
    ) -> None:
        """Run the handler. Raises only for a retry or for arguments that do not validate."""
        started_at = time.perf_counter()
        log.info("task.started", task=self.name, attempt=attempts + 1)
        args = self.args_model.model_validate(raw_args)
        try:
            await self.handler(args, resources)
        except ExternalServiceError as exc:
            if attempts < MAX_RETRIES:
                log.warning("task.retry_scheduled", task=self.name, reason=exc.message)
                raise
            await self._fail(args, resources, exc)
        except Exception as exc:
            await self._fail(args, resources, exc)
        else:
            duration_ms = round((time.perf_counter() - started_at) * 1000)
            log.info("task.completed", task=self.name, duration_ms=duration_ms)

    async def _fail(self, args: A, resources: TaskResources, exc: Exception) -> None:
        code = exc.code if isinstance(exc, AppError) else ErrorCode.INTERNAL
        if isinstance(exc, AppError) and exc.expose:
            log.info("task.rejected", task=self.name, code=code, reason=exc.message)
        else:
            log.error("task.failed", task=self.name, code=code, exc_info=exc)
        if self.on_failure is not None:
            await self.on_failure(args, resources, code)


# `Any`: tasks with different argument models share one registry.
_REGISTRY: dict[str, TaskDefinition[Any]] = {}


def task_with_context[A: TaskArgs](
    name: str,
    args_model: type[A],
    *,
    on_failure: FailureHandler[A] | None = None,
    cron: str | None = None,
) -> Callable[[TaskHandler[A]], TaskDefinition[A]]:
    """Register `async def handler(args, resources)` as the task `module.verb`.

    `on_failure` records a final failure, for example by marking an import failed.
    `cron` also runs the task on a schedule (UTC); its arguments must then all have defaults.
    """

    def register(handler: TaskHandler[A]) -> TaskDefinition[A]:
        if name in _REGISTRY:
            raise ValueError(f"task {name} is already registered")
        definition = TaskDefinition(name, args_model, handler, on_failure, cron)
        _REGISTRY[name] = definition
        return definition

    return register


class TaskQueue:
    """Lets the API queue jobs without knowing about Procrastinate."""

    def __init__(self, app: procrastinate.App) -> None:
        self._app = app

    async def defer[A: TaskArgs](self, task: TaskDefinition[A], args: A) -> int:
        """Queue a job, carrying the current request and user ids. Call after commit."""
        job_id = await self._app.configure_task(task.name).defer_async(
            args=args.model_dump(mode="json"),
            request_id=current_request_id(),
            user_id=current_user_id(),
        )
        log.info("task.deferred", task=task.name, job_id=job_id)
        return job_id


def get_task_queue(request: Request) -> TaskQueue:
    """Return the process-wide queue."""
    queue: TaskQueue = request.app.state.task_queue
    return queue


Queue = Annotated[TaskQueue, Depends(get_task_queue)]


def create_task_app(
    connector: BaseAsyncConnector, resources: TaskResources | None
) -> procrastinate.App:
    """Build a Procrastinate app holding every registered task.

    The API passes no resources: it queues jobs but never runs them.
    """
    app = procrastinate.App(
        connector=connector,
        # Arguments can hold an encrypted PDF password, so finished jobs must not linger.
        worker_defaults={"delete_jobs": "always"},
    )
    for definition in _REGISTRY.values():
        _add_task(app, definition, resources)
    return app


def _add_task(
    app: procrastinate.App, definition: TaskDefinition[Any], resources: TaskResources | None
) -> None:
    async def run(
        context: procrastinate.JobContext,
        timestamp: int | None = None,  # passed by Procrastinate to scheduled runs
        args: dict[str, Any] | None = None,
        request_id: str | None = None,
        user_id: str | None = None,
    ) -> None:
        if resources is None:
            raise RuntimeError("this process queues jobs but cannot run them")
        with log_context(job_id=context.job.id, request_id=request_id, user_id=user_id):
            await definition.run(args or {}, resources, attempts=context.job.attempts)

    retry = procrastinate.RetryStrategy(
        max_attempts=MAX_RETRIES,
        exponential_wait=RETRY_BACKOFF_SECONDS,
        retry_exceptions=[ExternalServiceError],
    )
    task = app.task(name=definition.name, pass_context=True, retry=retry)(run)
    if definition.cron is not None:
        app.periodic(cron=definition.cron)(task)
