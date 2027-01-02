import logging
import secrets
import time
from threading import Lock, Thread
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import and_, or_, select

from app.agents.actions import ApprovalDecision
from app.agents.approvals import ApprovalService
from app.api.dependencies import service, stream_service
from app.api.live import LiveResponse
from app.core.config import settings
from app.core.db import ai_slot
from app.models.tables import Approval, Conversation, Message
from app.schemas.household import Input
from app.services.household import HouseholdService
from app.services.rate_limit import limit

router = APIRouter(prefix="/ai", tags=["assistant"])
CALLS_MODEL = [Depends(ai_slot, scope="function")]  # Put this on every route that can.
STREAMS_MODEL = [Depends(ai_slot, scope="request")]
PROVIDER_WARM_SECONDS = 120
_provider_warmed = float("-inf")
_assistant_lock = Lock()
_assistant = "loading"


def assistant_failed():
    return _assistant == "failed"


def load_assistant():
    """Import the model and graph libraries, which take longer than the rest of the API together.

    Call it before taking any database lock. A failed import raises and is retried next time.
    """
    global _assistant, AIMessage, HumanMessage, Command, tracing_context
    global workflow_lock, close_pools, build_graph, provider_http, warm_provider
    with _assistant_lock:
        if _assistant == "loaded":
            return
        try:
            from langchain_core.messages import AIMessage, HumanMessage
            from langgraph.types import Command
            from langsmith import tracing_context

            from app.agents.checkpoints import close_pools, workflow_lock
            from app.agents.graph import build_graph, provider_http, warm_provider

            _assistant = "loaded"
        except Exception:
            _assistant = "failed"
            raise


def warm_assistant():
    try:
        load_assistant()
        provider_http()  # Loading the certificates takes a quarter of a second.
    except Exception as error:
        logging.getLogger("home_expense").critical(
            "assistant_unavailable category=%s module=%s",
            type(error).__name__,
            getattr(error, "name", None),
        )


def close_assistant():
    if _assistant == "loaded":
        close_pools()


def warm_provider_soon():
    """The chat page was opened, so a question is likely: connect to the provider meanwhile."""
    global _provider_warmed
    if settings().environment == "test" or _assistant != "loaded":
        return
    if time.monotonic() - _provider_warmed > PROVIDER_WARM_SECONDS:
        _provider_warmed = time.monotonic()
        Thread(target=warm_provider, name="warm-provider", daemon=True).start()


def __getattr__(name):
    # The names above stay importable and patchable before the first assistant request.
    if name in {
        "AIMessage",
        "HumanMessage",
        "Command",
        "tracing_context",
        "close_pools",
        "provider_http",
        "warm_provider",
        "workflow_lock",
        "build_graph",
    }:
        load_assistant()
        if name in globals():  # unittest.mock deletes a patched name, then looks it up again.
            return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


class ChatInput(Input):
    request_id: UUID
    content: str = Field(min_length=1, max_length=4000)


def graph_config(s, conversation):
    return {
        "configurable": {"thread_id": f"household:{s.scope}:conversation:{conversation}"},
        "recursion_limit": 24,
    }


def public_state(graph, config):
    state = graph.get_state(config).values
    if state.get("proposal"):
        return {
            "answer": "Review the exact changes below. No financial changes have been made.",
            "approval": state["proposal"],
            "outcome": None,
            "evidence": state.get("evidence", []),
        }
    answer = next(
        (
            m.content
            for m in reversed(state.get("messages", []))
            if isinstance(m, AIMessage) and isinstance(m.content, str) and m.content
        ),
        "Review the proposed changes below.",
    )
    return {
        "answer": answer,
        "approval": state.get("proposal"),
        "outcome": state.get("outcome"),
        "evidence": state.get("evidence", []),
    }


@router.get("/status")
def status(s: HouseholdService = Depends(service, scope="function")):
    enabled = bool(settings().openai_api_key.get_secret_value() and settings().openai_model)
    if enabled:
        warm_provider_soon()
    return {"configured": enabled, "model": settings().openai_model or None}


@router.get("/conversations")
def conversations(s: HouseholdService = Depends(service, scope="function")):
    return [
        {"id": str(c.id), "title": c.title}
        for c in s.db.scalars(
            select(Conversation)
            .where(Conversation.household_id == s.scope)
            .order_by(Conversation.created_at.desc())
            .limit(50)
        )
    ]


@router.post("/conversations", status_code=201)
def start(s: HouseholdService = Depends(service, scope="function")):
    record = Conversation(household_id=s.scope)
    s.db.add(record)
    s.db.flush()
    return {"id": str(record.id), "title": record.title}


@router.get("/conversations/{identifier}")
def history(
    identifier: UUID,
    before: UUID | None = None,
    s: HouseholdService = Depends(service, scope="function"),
):
    s.get(Conversation, identifier)
    query = select(Message).where(
        Message.household_id == s.scope, Message.conversation_id == identifier
    )
    if before:
        cursor = s.get(Message, before)
        if cursor.conversation_id != identifier:
            raise HTTPException(404, "Record not found")
        query = query.where(
            or_(
                Message.created_at < cursor.created_at,
                and_(Message.created_at == cursor.created_at, Message.id < cursor.id),
            )
        )
    newest = s.db.scalars(
        query.order_by(Message.created_at.desc(), Message.id.desc()).limit(100)
    ).all()
    messages = list(reversed(newest))
    pending = s.db.scalar(
        select(Approval)
        .where(
            Approval.household_id == s.scope,
            Approval.conversation_id == identifier,
            Approval.status == "pending",
        )
        .order_by(Approval.created_at.desc())
        .limit(1)
    )
    return {
        "messages": [{"id": str(m.id), "role": m.role, "content": m.content} for m in messages],
        "older_cursor": str(messages[0].id) if len(messages) == 100 else None,
        "approval": ApprovalService(s).present(pending) if pending else None,
    }


@router.post("/conversations/{identifier}/messages", dependencies=CALLS_MODEL)
def chat(
    identifier: UUID, body: ChatInput, s: HouseholdService = Depends(service, scope="function")
):
    return answer_message(identifier, body, s)


@router.post("/conversations/{identifier}/messages/stream", dependencies=STREAMS_MODEL)
def chat_stream(
    identifier: UUID,
    body: ChatInput,
    s: HouseholdService = Depends(stream_service, scope="request"),
):
    """The same answer as chat(), with its text sent while the model writes it."""

    def work(on_text):
        try:
            return answer_message(identifier, body, s, on_text)
        except Exception:
            s.db.rollback()  # The error may be sent as an event, which get_db never sees.
            raise

    return LiveResponse(work)


def answer_message(identifier, body, s, on_text=None):
    if not settings().openai_api_key.get_secret_value() or not settings().openai_model:
        raise HTTPException(503, "Configure the backend OpenAI key and OPENAI_MODEL first")
    load_assistant()
    limit(s.db, "ai-user:" + str(s.user.id), 20)
    s.get(Conversation, identifier, lock=True)
    config = graph_config(s, identifier)
    with (
        workflow_lock(s.scope, identifier) as checkpointer,
        tracing_context(enabled=False),
    ):
        graph = build_graph(s, identifier, checkpointer, on_text=on_text)
        snapshot = graph.get_state(config)
        previous = s.db.scalar(
            select(Message).where(
                Message.household_id == s.scope,
                Message.id == body.request_id,
                Message.conversation_id == identifier,
            )
        )
        if previous and previous.content != body.content:
            raise HTTPException(409, "Message retry must have the same content")
        if snapshot.values.get("request_id") == str(body.request_id):
            if not snapshot.next or snapshot.values.get("proposal"):
                return public_state(graph, config)
            raise HTTPException(
                409, "The prior request was interrupted. Resume that workflow first."
            )
        if snapshot.next:
            raise HTTPException(409, "Approve or cancel pending changes before another message")
        if not previous:
            s.db.add(
                Message(
                    id=body.request_id,
                    household_id=s.scope,
                    conversation_id=identifier,
                    role="user",
                    content=body.content,
                )
            )
            s.db.commit()
        graph.invoke(
            {
                "messages": [HumanMessage(id=str(body.request_id), content=body.content)],
                "steps": 0,
                "evidence": [],
                "proposal": None,
                "outcome": None,
                "request_id": str(body.request_id),
            },
            config,
        )
        result = public_state(graph, config)
        s.db.add(
            Message(
                household_id=s.scope,
                conversation_id=identifier,
                role="assistant",
                content=result["answer"],
            )
        )
        s.db.commit()
        return result


@router.post("/approvals/{identifier}")
def decide(
    identifier: UUID,
    body: ApprovalDecision,
    s: HouseholdService = Depends(service, scope="function"),
):
    approval = s.get(Approval, identifier)
    if approval.user_id != s.user.id:
        raise HTTPException(404, "Record not found")
    if not secrets.compare_digest(approval.digest, body.digest):
        raise HTTPException(403, "Approval does not match the exact reviewed changes")
    load_assistant()
    config = graph_config(s, approval.conversation_id)
    with (
        workflow_lock(s.scope, approval.conversation_id) as checkpointer,
        tracing_context(enabled=False),
    ):
        # No model call happens when resuming an approval; graph execution is deterministic.
        graph = build_graph(s, approval.conversation_id, checkpointer)
        snapshot = graph.get_state(config)
        if not snapshot.next:
            return {"outcome": ApprovalService(s).execute(identifier, body.digest, body.approved)}
        if snapshot.values.get("proposal", {}).get("approval") != str(identifier):
            raise HTTPException(409, "This approval does not belong to the pending workflow")
        graph.invoke(
            Command(
                resume={
                    "approval": str(identifier),
                    "digest": body.digest,
                    "approved": body.approved,
                }
            ),
            config,
        )
        result = public_state(graph, config)
        s.db.add(
            Message(
                household_id=s.scope,
                conversation_id=approval.conversation_id,
                role="assistant",
                content=result["answer"],
            )
        )
        s.db.commit()
        return result


@router.post("/conversations/{identifier}/resume", dependencies=CALLS_MODEL)
def resume(identifier: UUID, s: HouseholdService = Depends(service, scope="function")):
    limit(s.db, "ai-user:" + str(s.user.id), 20)
    s.get(Conversation, identifier)
    load_assistant()
    config = graph_config(s, identifier)
    with (
        workflow_lock(s.scope, identifier) as checkpointer,
        tracing_context(enabled=False),
    ):
        graph = build_graph(s, identifier, checkpointer)
        snapshot = graph.get_state(config)
        if snapshot.next and not snapshot.values.get("proposal"):
            graph.invoke(None, config)
            result = public_state(graph, config)
            s.db.add(
                Message(
                    household_id=s.scope,
                    conversation_id=identifier,
                    role="assistant",
                    content=result["answer"],
                )
            )
        result = public_state(graph, config)
        s.db.commit()
        return result
