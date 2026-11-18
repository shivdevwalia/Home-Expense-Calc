import hashlib
from contextlib import contextmanager

import psycopg
from fastapi import HTTPException
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.conninfo import make_conninfo

from app.core.config import settings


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


@contextmanager
def workflow_lock(household, conversation):
    # Session advisory lock survives domain commits and serializes graph writers across workers.
    key = int.from_bytes(
        hashlib.sha256(f"{household}:{conversation}".encode()).digest()[:8], "big", signed=True
    )
    with psycopg.connect(conninfo(), autocommit=True) as connection:
        if not connection.execute("SELECT pg_try_advisory_lock(%s)", (key,)).fetchone()[0]:
            raise HTTPException(
                409, "This conversation is processing another request. Try again shortly."
            )
        try:
            yield
        finally:
            connection.execute("SELECT pg_advisory_unlock(%s)", (key,))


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
