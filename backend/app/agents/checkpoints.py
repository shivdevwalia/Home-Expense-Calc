import hashlib
from contextlib import contextmanager
from threading import Lock

import psycopg
from fastapi import HTTPException
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.config import settings
from app.core.db import DB_SLOTS

_pools: dict[str, ConnectionPool] = {}
_pools_lock = Lock()


def conninfo(schema="v3_agent"):
    # Called only with a server-controlled schema; connection credentials never leave this module.
    return make_conninfo(
        settings()
        .database_url.get_secret_value()
        .replace("postgresql+psycopg://", "postgresql://", 1),
        options=f"-csearch_path={schema}",
        connect_timeout=5,
    )


@contextmanager
def saver():
    with PostgresSaver.from_conn_string(conninfo()) as checkpointer:
        yield checkpointer


def pool():
    target = conninfo()
    with _pools_lock:
        if target not in _pools:
            _pools[target] = ConnectionPool(
                target,
                min_size=0,
                max_size=DB_SLOTS,  # Every caller holds a DB slot, so nobody waits here.
                timeout=10,
                check=ConnectionPool.check_connection,  # Survives a database restart.
                kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
                open=True,
            )
        return _pools[target]


def close_pools():
    with _pools_lock:
        while _pools:
            _pools.popitem()[1].close()


@contextmanager
def workflow_lock(household, conversation):
    """Lock one conversation and yield its checkpointer, on a single reused connection."""
    # Session advisory lock survives domain commits and serializes graph writers across workers.
    key = int.from_bytes(
        hashlib.sha256(f"{household}:{conversation}".encode()).digest()[:8], "big", signed=True
    )
    with pool().connection() as connection:
        locked = connection.execute("SELECT pg_try_advisory_lock(%s) AS locked", (key,)).fetchone()
        if not locked["locked"]:
            raise HTTPException(
                409, "This conversation is processing another request. Try again shortly."
            )
        try:
            yield PostgresSaver(connection)
        finally:
            try:
                connection.execute("SELECT pg_advisory_unlock(%s)", (key,))
            except psycopg.Error:
                connection.close()  # Ends the session and its lock; the pool replaces it.


if __name__ == "__main__":
    from psycopg import sql

    raw = (
        settings()
        .database_url.get_secret_value()
        .replace("postgresql+psycopg://", "postgresql://", 1)
    )
    with psycopg.connect(raw, autocommit=True, connect_timeout=5) as connection:
        connection.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS {} ").format(sql.Identifier("v3_agent"))
        )
    with saver() as checkpointer:
        checkpointer.setup()
    print("LangGraph PostgreSQL checkpoint schema initialized. No financial data changed.")
