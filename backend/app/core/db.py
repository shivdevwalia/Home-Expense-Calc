import logging
from contextlib import asynccontextmanager, suppress
from functools import lru_cache

import anyio
from fastapi import Depends, HTTPException, Request
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import ClientDisconnect

from app.core.config import settings

# A request that holds a connection needs a free worker thread (40 per process) for each next
# step. Requests therefore queue on the event loop, before taking either. If more than 40 could
# wait for a connection inside a thread, the ones holding the connections could never finish.
DB_SLOTS = 15  # Also the pool size, so a request with a slot finds a connection.
AI_SLOTS = 10  # Requests that call the model keep their DB slot meanwhile; leave some for others.
QUEUE_SECONDS = 10
db_slots, ai_slots = anyio.Semaphore(DB_SLOTS), anyio.Semaphore(AI_SLOTS)


@asynccontextmanager
async def _hold(slots, request: Request):
    held = False

    async def leave_on_disconnect():
        while (await request.receive())["type"] != "http.disconnect":
            pass
        queue.cancel_scope.cancel()

    try:
        try:
            slots.acquire_nowait()
            held = True
        except anyio.WouldBlock:
            with anyio.move_on_after(QUEUE_SECONDS) as wait, suppress(ClientDisconnect):
                with suppress(RuntimeError):  # An upload form was already read to its end.
                    await request.body()  # Cached, so listening below cannot swallow it.
                async with anyio.create_task_group() as queue:
                    queue.start_soon(leave_on_disconnect)
                    await slots.acquire()
                    held = True
                    queue.cancel_scope.cancel()
            if wait.cancelled_caught:
                logging.getLogger("home_expense").warning("request_rejected category=ServerBusy")
        if not held:  # Waited too long, or the client hung up and nobody reads the answer.
            raise HTTPException(
                503, "The server is busy. Please try again shortly.", headers={"Retry-After": "5"}
            )
        yield
    finally:
        if held:
            slots.release()


async def db_slot(request: Request):
    async with _hold(db_slots, request):
        yield


async def ai_slot(request: Request):
    async with _hold(ai_slots, request):
        yield


@lru_cache
def session_factory() -> sessionmaker[Session]:
    engine = create_engine(
        settings().database_url.get_secret_value(),
        pool_pre_ping=True,
        pool_size=DB_SLOTS,
        max_overflow=0,
        connect_args={"connect_timeout": 5},
    )
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_db(_slot=Depends(db_slot, scope="function")):
    with session_factory()() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def get_stream_db(_slot=Depends(db_slot, scope="request")):
    """get_db for a streamed answer: kept until the last byte, not until the route returns."""
    yield from get_db(None)
