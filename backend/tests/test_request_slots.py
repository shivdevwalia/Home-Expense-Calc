"""Requests queue for a slot before taking a worker thread or a connection. No PostgreSQL needed."""

import asyncio
import threading
import time

import anyio
import httpx
import pytest
from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import QueuePool

from app.api import agent
from app.core import db as core
from app.main import app as real_app


def query(db=Depends(core.get_db, scope="function")):
    db.execute(text("SELECT 1"))
    return db


@pytest.fixture
def pool(monkeypatch):
    """The app's own get_db on a pool of the production size that gives up after 3 s, not 30 s."""
    engine = create_engine(
        "sqlite://",
        poolclass=QueuePool,
        pool_size=15,
        max_overflow=0,
        pool_timeout=3,
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(core, "session_factory", lambda: sessionmaker(bind=engine))
    yield engine.pool
    assert engine.pool.checkedout() == 0
    engine.dispose()


@pytest.fixture
def one_slot(pool, monkeypatch):
    slots = anyio.Semaphore(1)
    monkeypatch.setattr(core, "db_slots", slots)
    yield slots
    assert (slots.value, slots.statistics().tasks_waiting) == (1, 0)


def client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app, raise_app_exceptions=False), base_url="http://test"
    )


async def until(condition):
    with anyio.fail_after(5):
        while not condition():
            await asyncio.sleep(0.005)


def test_burst_does_not_freeze_the_server(pool):
    app = FastAPI()

    @app.get("/page")
    def page(db=Depends(query, scope="function")):
        time.sleep(0.02)
        return db.scalar(text("SELECT 1"))

    @app.get("/health")
    def health():
        return "ok"

    def outside_request():  # Such as a recovery email being recorded from its own thread.
        with core.session_factory()() as db:
            db.execute(text("SELECT 1"))
            time.sleep(0.02)

    async def burst():
        async with client(app) as http:
            others = [threading.Thread(target=outside_request) for _ in range(20)]
            pages = [asyncio.create_task(http.get("/page")) for _ in range(120)]
            for thread in others:
                thread.start()
            await asyncio.sleep(0.05)
            started = time.perf_counter()
            assert (await http.get("/health")).status_code == 200
            waited = time.perf_counter() - started
            statuses = [(await page).status_code for page in pages]
            for thread in others:
                await asyncio.to_thread(thread.join)
            return waited, statuses

    waited, statuses = asyncio.run(burst())
    assert statuses == [200] * 120
    assert waited < 2


def test_slow_chats_leave_threads_and_connections_for_everyone_else(pool):
    app = FastAPI()
    answer, thinking = threading.Event(), []

    @app.post("/chat", dependencies=agent.CALLS_MODEL)
    def chat(db=Depends(query, scope="function")):
        thinking.append(1)
        assert answer.wait(10)

    @app.get("/page")
    def page(db=Depends(query, scope="function")):
        return "ok"

    async def run():
        async with client(app) as http:
            chats = [asyncio.create_task(http.post("/chat")) for _ in range(45)]
            try:
                await until(lambda: len(thinking) == core.AI_SLOTS)
                with anyio.fail_after(2):
                    pages = await asyncio.gather(*(http.get("/page") for _ in range(60)))
                assert {page.status_code for page in pages} == {200}
                assert len(thinking) == core.AI_SLOTS
            finally:
                answer.set()
            assert {(await chat).status_code for chat in chats} == {200}

    asyncio.run(run())


def test_every_model_route_and_readiness_check_queues():
    def slots(path):
        route = next(r for r in [*agent.router.routes, *real_app.routes] if r.path == path)
        return [d.call for d in route.dependant.dependencies]

    # First, so a chat waiting for its turn does not occupy a DB slot.
    assert slots("/ai/conversations/{identifier}/messages")[0] is core.ai_slot
    assert slots("/ai/conversations/{identifier}/resume")[0] is core.ai_slot
    assert slots("/ai/conversations/{identifier}/messages/stream")[0] is core.ai_slot
    assert core.db_slot in slots("/api/ready")
    assert core.AI_SLOTS < core.DB_SLOTS < 40
    pool = core.session_factory().kw["bind"].pool
    assert pool.size() + pool._max_overflow == core.DB_SLOTS


def test_wait_is_bounded_and_answers_503(one_slot, monkeypatch):
    monkeypatch.setattr(core, "QUEUE_SECONDS", 0.05)
    app = FastAPI()
    app.get("/page")(lambda db=Depends(query, scope="function"): "ok")

    async def run():
        async with client(app) as http:
            await one_slot.acquire()
            busy = await http.get("/page")
            assert (busy.status_code, busy.headers["retry-after"]) == (503, "5")
            assert busy.json()["detail"] == "The server is busy. Please try again shortly."
            one_slot.release()
            assert (await http.get("/page")).status_code == 200

    asyncio.run(run())


def test_client_that_hangs_up_leaves_the_queue(one_slot):
    app = FastAPI()
    ran = []
    app.get("/page")(lambda db=Depends(query, scope="function"): ran.append(1))
    # The same kind of middleware as the real app; it wraps the disconnect message.
    app.middleware("http")(lambda request, call_next: call_next(request))

    async def run():
        await one_slot.acquire()
        gone = asyncio.Event()
        messages = [{"type": "http.request", "body": b"", "more_body": False}]

        async def receive():
            if messages:
                return messages.pop()
            await gone.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            pass

        scope = {"type": "http", "method": "GET", "path": "/page", "headers": []}
        scope |= {"query_string": b"", "root_path": ""}
        request = asyncio.create_task(app(scope, receive, send))
        await until(lambda: one_slot.statistics().tasks_waiting == 1)
        gone.set()
        await until(lambda: one_slot.statistics().tasks_waiting == 0)
        await request
        one_slot.release()

    asyncio.run(run())
    assert ran == []


def test_queued_request_keeps_its_body(one_slot):
    app = FastAPI()

    @app.delete("/raw")
    async def raw(request: Request, db=Depends(query, scope="function")):
        return (await request.body()).decode()

    @app.put("/form")
    async def form(file: UploadFile, db=Depends(query, scope="function")):
        return (await file.read()).decode()

    async def run():
        async with client(app) as http:
            await one_slot.acquire()
            calls = [
                asyncio.create_task(http.request("DELETE", "/raw", content="kept")),
                asyncio.create_task(http.put("/form", files={"file": ("a.txt", b"kept")})),
            ]
            await until(lambda: one_slot.statistics().tasks_waiting == 2)
            one_slot.release()
            for call in calls:
                assert ((await call).status_code, (await call).json()) == (200, "kept")

    asyncio.run(run())


def test_every_outcome_returns_the_connection_and_then_the_slot(one_slot, pool, monkeypatch):
    app = FastAPI()
    in_use = []
    release = one_slot.release

    class Watched:
        acquire_nowait, acquire = one_slot.acquire_nowait, one_slot.acquire

        def release(self):
            in_use.append(pool.checkedout())
            release()

    monkeypatch.setattr(core, "db_slots", Watched())

    @app.get("/{outcome}")
    def page(outcome: str, number: int = 0, db=Depends(query, scope="function")):
        if outcome == "refused":
            raise HTTPException(409)
        if outcome == "crash":
            raise RuntimeError
        if outcome == "commit":
            db.commit = lambda: 1 / 0

    async def run():
        async with client(app) as http:
            paths = ["/ok", "/refused", "/crash", "/commit", "/ok?number=x"]
            return [(await http.get(path)).status_code for path in paths]

    assert asyncio.run(run()) == [200, 409, 500, 500, 422]
    assert in_use == [0] * 5
