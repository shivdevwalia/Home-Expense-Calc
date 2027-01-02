import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.conninfo import make_conninfo
from pydantic import SecretStr
from sqlalchemy import func, select, text

from app.core.config import settings
from app.main import app
from app.models.tables import Approval, Conversation, Expense, Message

pytestmark = pytest.mark.integration
ORIGIN = {"origin": "http://localhost:3000"}


@pytest.mark.parametrize("refuses_fresh_read", [False, True])
def test_same_attendance_question_reloads_after_external_edit(
    postgres, monkeypatch, refuses_fresh_read
):
    from app.agents.graph import ReadQuery

    with TestClient(app) as client:
        headers, conversation, _ = initialize(postgres, monkeypatch, client)
        role = next(
            s["id"]
            for c in client.get("/api/catalog").json()
            if c["name"] == "Household Help"
            for s in c["subcategories"]
            if s["name"] == "Cook"
        )
        person = client.post(
            "/api/staff",
            headers=headers,
            json={"name": "Attendance Test", "role_id": role, "salary": "9000"},
        ).json()
        identity = person["identity"]
        period = client.get("/api/staff").json()[0]["period"][:7]
        days = [f"{period}-{d:02}" for d in [1, 2, 3]]
        url = f"/api/staff/{identity}/attendance"
        assert (
            client.put(
                url,
                headers=headers,
                json={
                    "saved": {},
                    "selected": days[:2],
                    "visited_periods": [f"{period}-01"],
                    "deduct_new": False,
                },
            ).status_code
            == 200
        )

        def read(identifier):
            return AIMessage(
                content="",
                tool_calls=[
                    {
                        "id": identifier,
                        "name": "read_household",
                        "args": {"operation": "staff", "absences_more_than": 2},
                    }
                ],
            )

        responses = [read("attendance-1"), AIMessage(content="No one has more than two absences.")]
        if refuses_fresh_read:
            responses += [AIMessage(content="No one has more than two absences.")]
        else:
            responses += [
                read("attendance-2"),
                AIMessage(content="Attendance Test has 3 absences."),
            ]
        model = Model(responses)
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: model)
        chat_url = f"/api/ai/conversations/{conversation}/messages"
        question = "Which helper missed more than two days?"  # Nothing is read ahead for this.
        first = client.post(
            chat_url, headers=headers, json={"request_id": str(uuid4()), "content": question}
        )
        assert first.status_code == 200
        assert first.json()["evidence"][0]["result"]["people"] == []
        assert (
            client.put(
                url,
                headers=headers,
                json={
                    "saved": {d: False for d in days[:2]},
                    "selected": days,
                    "visited_periods": [f"{period}-01"],
                    "deduct_new": False,
                },
            ).status_code
            == 200
        )
        second = client.post(
            chat_url, headers=headers, json={"request_id": str(uuid4()), "content": question}
        )
        assert model.tool_choice == {"type": "function", "function": {"name": "read_household"}}
        if refuses_fresh_read:
            assert second.status_code == 503
            assert "Could not verify current" in second.json()["detail"]
            assert "No one" not in second.text
        else:
            assert second.status_code == 200, second.text
            people = second.json()["evidence"][0]["result"]["people"]
            assert len(people) == 1 and people[0]["calculation"]["absences"] == 3
            assert people[0]["calculation"]["deductible_absences"] == 0
            assert "Attendance Test" in second.json()["answer"]
        # Old checkpoints remain readable, but the model sees the explicit new field name.
        assert ReadQuery(operation="staff", minimum_absences=2).absences_more_than == 2
        assert "absences_more_than" in ReadQuery.model_json_schema()["properties"]
        assert "minimum_absences" not in ReadQuery.model_json_schema()["properties"]


class Model:
    def __init__(self, responses):
        self.responses = list(responses)

    def bind_tools(self, *args, **kwargs):
        return self

    def bind(self, **kwargs):
        self.tool_choice = kwargs.get("tool_choice")
        return self

    def invoke(self, messages):
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def initialize(postgres, monkeypatch, client):
    with postgres() as db:
        schema = db.scalar(text("SELECT current_schema()"))
    raw = make_conninfo(
        os.environ["TEST_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://"),
        options=f"-csearch_path={schema}",
    )
    monkeypatch.setattr("app.agents.checkpoints.conninfo", lambda schema="v3_agent": raw)
    monkeypatch.setattr(settings(), "openai_api_key", SecretStr("synthetic-key-not-real"))
    with PostgresSaver.from_conn_string(raw) as checkpointer:
        checkpointer.setup()
    result = client.post(
        "/api/auth/signup",
        headers=ORIGIN,
        json={"email": "agent-api@example.com", "password": "agent-test-password"},
    )
    assert result.status_code == 201
    headers = {**ORIGIN, "x-csrf-token": result.json()["csrf"]}
    conversation = client.post("/api/ai/conversations", headers=headers).json()["id"]
    sub = next(
        s["id"]
        for c in client.get("/api/catalog").json()
        if c["name"] == "Food & Groceries"
        for s in c["subcategories"]
        if s["name"] == "Groceries"
    )
    return headers, conversation, sub


def test_chat_retry_and_approval_are_exact_and_idempotent(postgres, monkeypatch):
    with TestClient(app) as client:
        headers, conversation, sub = initialize(postgres, monkeypatch, client)
        model = Model(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "id": "change",
                            "name": "prepare_changes",
                            "args": {
                                "actions": [
                                    {
                                        "kind": "increment_expense",
                                        "subcategory_id": sub,
                                        "amount": "2000",
                                    }
                                ]
                            },
                        }
                    ],
                )
            ]
        )
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: model)
        body = {"request_id": str(uuid4()), "content": "Add 2000 to groceries"}
        first = client.post(
            f"/api/ai/conversations/{conversation}/messages", headers=headers, json=body
        )
        assert first.status_code == 200, first.text
        proposal = first.json()["approval"]
        replay = client.post(
            f"/api/ai/conversations/{conversation}/messages", headers=headers, json=body
        )
        assert replay.status_code == 200
        assert replay.json()["approval"]["approval"] == proposal["approval"]
        with postgres() as db:
            assert db.scalar(select(Expense)) is None
        url = f"/api/ai/approvals/{proposal['approval']}"
        assert (
            client.post(
                url, headers=headers, json={"digest": "0" * 64, "approved": True}
            ).status_code
            == 403
        )
        decision = {"digest": proposal["digest"], "approved": True}
        assert (
            client.post(url, headers=headers, json=decision).json()["outcome"]["status"]
            == "executed"
        )
        assert (
            client.post(url, headers=headers, json=decision).json()["outcome"]["replayed"] is True
        )
        with postgres() as db:
            assert db.scalar(select(Expense)).amount == 2000
            assert (
                db.scalar(select(func.count()).select_from(Message).where(Message.role == "user"))
                == 1
            )


def test_model_failure_has_no_write_and_resume_persists_answer(postgres, monkeypatch):
    with TestClient(app) as client:
        headers, conversation, _ = initialize(postgres, monkeypatch, client)
        models = iter(
            [
                Model([TimeoutError("do not expose provider internals")]),
                Model([AIMessage(content="Please specify the month you want to inspect.")]),
            ]
        )
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: next(models))
        result = client.post(
            f"/api/ai/conversations/{conversation}/messages",
            headers=headers,
            json={"request_id": str(uuid4()), "content": "Which month?"},
        )
        assert result.status_code == 500
        assert "provider internals" not in result.text
        resumed = client.post(f"/api/ai/conversations/{conversation}/resume", headers=headers)
        assert resumed.status_code == 200, resumed.text
        messages = client.get(f"/api/ai/conversations/{conversation}").json()["messages"]
        assert messages[-1]["content"] == "Please specify the month you want to inspect."
        with postgres() as db:
            assert db.scalar(select(Expense)) is None


def test_provider_auth_failure_is_actionable_redacted_and_resumable(postgres, monkeypatch):
    from langchain_core.exceptions import ModelAuthenticationError

    with TestClient(app) as client:
        headers, conversation, _ = initialize(postgres, monkeypatch, client)
        models = iter(
            [
                Model([ModelAuthenticationError("provider body contains private-test-secret")]),
                Model([AIMessage(content="Your recorded spending is zero.")]),
            ]
        )
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: next(models))
        result = client.post(
            f"/api/ai/conversations/{conversation}/messages",
            headers=headers,
            json={"request_id": str(uuid4()), "content": "What is my spending?"},
        )
        assert result.status_code == 503
        assert "AI provider authentication failed" in result.json()["detail"]
        assert "private-test-secret" not in result.text
        with postgres() as db:
            assert db.scalar(select(Expense)) is None
        resumed = client.post(f"/api/ai/conversations/{conversation}/resume", headers=headers)
        assert resumed.status_code == 200
        assert resumed.json()["answer"] == "Your recorded spending is zero."


def tool_call(name, **args):
    return {"id": str(uuid4()), "name": name, "args": args}


def expense_change(subcategory, amount="5"):
    action = {"kind": "set_expense", "subcategory_id": str(subcategory), "amount": amount}
    return tool_call("prepare_changes", actions=[action])


def test_no_transaction_is_open_during_any_model_call(postgres, monkeypatch):
    pool, checked_out = postgres.kw["bind"].pool, []

    class WatchingModel(Model):
        def invoke(self, messages):
            checked_out.append(pool.checkedout())
            return super().invoke(messages)

    with TestClient(app) as client:
        headers, conversation, sub = initialize(postgres, monkeypatch, client)
        request = {"request_id": str(uuid4()), "content": "Set groceries to 5"}
        with postgres() as db:
            # A retry whose message was saved but never reached the graph skips the route's commit.
            household = db.scalar(select(Conversation.household_id))
            db.add(
                Message(
                    id=request["request_id"],
                    household_id=household,
                    conversation_id=conversation,
                    role="user",
                    content=request["content"],
                )
            )
            db.commit()
        read = tool_call("read_household", operation="expenses")
        model = WatchingModel(
            [
                AIMessage(content="", tool_calls=[read]),
                AIMessage(content="", tool_calls=[expense_change(uuid4())]),  # HTTPException
                AIMessage(content="", tool_calls=[expense_change("staff_x")]),  # ValidationError
                TimeoutError("synthetic timeout"),
                AIMessage(content="", tool_calls=[expense_change(sub)]),
            ]
        )
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: model)
        url = f"/api/ai/conversations/{conversation}"
        assert client.post(f"{url}/messages", headers=headers, json=request).status_code == 500
        # First call, after a read, after each kind of failed prepare.
        assert checked_out == [0, 0, 0, 0]
        resumed = client.post(f"{url}/resume", headers=headers)
        assert resumed.status_code == 200, resumed.text
        assert checked_out == [0] * 5
        proposal = resumed.json()["approval"]
        with postgres() as db:
            assert str(db.scalar(select(Approval.id))) == proposal["approval"]
        decided = client.post(
            f"/api/ai/approvals/{proposal['approval']}",
            headers=headers,
            json={"digest": proposal["digest"], "approved": True},
        )
        assert decided.json()["outcome"]["status"] == "executed"
        assert pool.checkedout() == 0


@pytest.mark.parametrize("database_error", [False, True])
def test_failed_prepare_leaves_nothing_behind(postgres, monkeypatch, database_error):
    from app.agents.approvals import ApprovalService

    present, failures = ApprovalService.present, [True]

    def fail_once_after_flush(self, record):
        if failures:
            failures.pop()
            if database_error:
                self.db.execute(text("SELECT 1 / 0"))
            raise RuntimeError("synthetic failure after the proposal was flushed")
        return present(self, record)

    monkeypatch.setattr(ApprovalService, "present", fail_once_after_flush)
    with TestClient(app) as client:
        headers, conversation, sub = initialize(postgres, monkeypatch, client)
        # The second call commits, so it must not carry the first call's rows with it.
        model = Model(
            [AIMessage(content="", tool_calls=[expense_change(sub, "5"), expense_change(sub, "7")])]
        )
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: model)
        result = client.post(
            f"/api/ai/conversations/{conversation}/messages",
            headers=headers,
            json={"request_id": str(uuid4()), "content": "Set groceries"},
        )
        assert result.status_code == 200, result.text
        proposal = result.json()["approval"]
        assert proposal["changes"][0]["action"]["amount"] == "7"
        with postgres() as db:
            assert [str(x) for x in db.scalars(select(Approval.id))] == [proposal["approval"]]
            assert db.scalar(select(Expense)) is None


class StreamingModel(Model):
    """Sends every answer in pieces, like the provider."""

    def stream(self, messages):
        from langchain_core.messages import AIMessageChunk

        self.seen = messages
        for piece in self.responses.pop(0):
            if isinstance(piece, Exception):
                raise piece
            yield AIMessageChunk(**piece)


def ask(client, headers, conversation, content):
    response = client.post(
        f"/api/ai/conversations/{conversation}/messages/stream",
        headers=headers,
        json={"request_id": str(uuid4()), "content": content},
    )
    return response, [json.loads(line) for line in response.text.splitlines()]


def test_stream_sends_text_then_the_saved_answer(postgres, monkeypatch):
    with TestClient(app) as client:
        headers, conversation, _ = initialize(postgres, monkeypatch, client)
        model = StreamingModel([[{"content": "Nothing "}, {"content": "spent yet."}]])
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: model)
        response, events = ask(client, headers, conversation, "Describe my spending this month")
        assert response.headers["cache-control"] == "no-store, no-transform"
        assert [e.get("text") for e in events[:-1]] == ["Nothing ", "spent yet."]
        assert events[-1]["type"] == "done"
        assert events[-1]["result"]["answer"] == "Nothing spent yet."
        # One model call: the records were read before it and are shown as its evidence.
        assert events[-1]["result"]["evidence"][0]["query"]["operation"] == "expenses"
        assert model.seen[-1].type == "tool"
        history = client.get(f"/api/ai/conversations/{conversation}").json()["messages"]
        assert [m["content"] for m in history] == [
            "Describe my spending this month",
            "Nothing spent yet.",
        ]


def test_stream_failures_are_clean_and_resumable(postgres, monkeypatch):
    with TestClient(app, raise_server_exceptions=False) as client:
        headers, conversation, sub = initialize(postgres, monkeypatch, client)
        args = json.dumps({"actions": [expense_change(sub)["args"]["actions"][0]]})
        cut_off = {"name": "prepare_changes", "args": args[:-1], "id": "cut", "index": 0}
        model = StreamingModel(
            [
                [TimeoutError("provider internals")],
                [{"content": "Partial"}, TimeoutError("provider internals")],
                [{"content": "", "tool_call_chunks": [cut_off]}],
            ]
        )
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: model)
        # Before any text it is an ordinary HTTP error, afterwards an event.
        response, _ = ask(client, headers, conversation, "Hello")
        assert response.status_code == 500 and "internals" not in response.text
        for status, detail in [(200, "Request failed"), (503, "cut off")]:
            conversation = client.post("/api/ai/conversations", headers=headers).json()["id"]
            response, events = ask(client, headers, conversation, "Hello")
            assert response.status_code == status and "internals" not in response.text
            assert detail in events[-1]["detail"]
        with postgres() as db:
            assert db.scalar(select(Approval)) is None
        model.responses = [AIMessage(content="Hello there.")]
        resumed = client.post(f"/api/ai/conversations/{conversation}/resume", headers=headers)
        assert resumed.json()["answer"] == "Hello there."
        other = client.post(
            f"/api/ai/conversations/{uuid4()}/messages/stream",
            headers=headers,
            json={"request_id": str(uuid4()), "content": "Hello"},
        )
        assert other.status_code == 404


def test_common_questions_need_no_model_and_are_never_stale(postgres, monkeypatch):
    with TestClient(app) as client:
        headers, conversation, sub = initialize(postgres, monkeypatch, client)
        monkeypatch.setattr("app.agents.graph.ChatOpenAI", lambda **kwargs: Model([]))

        def answer(question):
            return ask(client, headers, conversation, question)[1][-1]["result"]

        question = "How much did I spend this month?"
        assert " is ₹0: " in answer(question)["answer"]
        saved = client.put(f"/api/expenses/{sub}", headers=headers, json={"amount": "1234"})
        assert saved.status_code == 200, saved.text
        result = answer(question)
        assert " is ₹1,234: " in result["answer"]
        assert result["evidence"][0]["query"]["operation"] == "expenses"
        assert answer("Which bills are unpaid?")["answer"] == "There are no unpaid bills on record."
        nobody = answer("Who was absent more than twice this month?")["answer"]
        assert nobody.startswith("Nobody was absent more than 2 days")
