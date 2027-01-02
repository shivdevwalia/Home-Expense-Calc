"""The assistant libraries load after startup; each case needs a fresh interpreter."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

LIBRARIES = "{'langchain_core', 'langchain_openai', 'langgraph', 'langsmith', 'openai'}"


def run(code):
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).parents[1],
        env={**os.environ, "OPENAI_API_KEY": ""},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return result


def test_startup_registers_every_route_without_loading_the_assistant():
    run(f"""
import sys
from app.main import app
assert not {LIBRARIES} & set(sys.modules)
paths = app.openapi()["paths"]
assert "/api/ai/conversations/{{identifier}}/messages" in paths
assert "/api/ai/conversations/{{identifier}}/resume" in paths
assert "/api/ai/approvals/{{identifier}}" in paths
""")


def test_simultaneous_first_uses_share_one_complete_load():
    run("""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app.api import agent
barrier = Barrier(8)
def use(_):
    barrier.wait()
    agent.load_assistant()
    return agent.build_graph, agent.workflow_lock, agent.HumanMessage, agent.Command
with ThreadPoolExecutor(8) as pool:
    results = list(pool.map(use, range(8)))
assert len(set(results)) == 1
""")


def test_names_patched_before_the_first_load_stay_patched():
    run("""
from unittest.mock import patch
from app.api import agent
with patch("app.api.agent.build_graph", "fake"):
    agent.load_assistant()
    assert agent.build_graph == "fake"
from app.agents.graph import build_graph
assert agent.build_graph is build_graph
assert not hasattr(agent, "missing")
""")


@pytest.mark.parametrize("broken", ["langgraph.types", "langchain_openai", "openai"])
def test_broken_assistant_install_is_reported_and_recovers(broken):
    result = run(f"""
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from fastapi.testclient import TestClient
import app.main as main
from app.api import agent
main.session_factory = lambda: lambda: nullcontext(SimpleNamespace(execute=lambda q: None))
sys.modules[{broken!r}] = None  # Python raises ModuleNotFoundError for a None entry.
agent.warm_assistant()
client = TestClient(main.app)
assert client.get("/api/health").status_code == 200
ready = client.get("/api/ready")
assert (ready.status_code, ready.json()) == (503, {{"status": "assistant unavailable"}})
try:
    agent.load_assistant()
except ModuleNotFoundError as error:
    assert error.name == {broken!r}
else:
    raise AssertionError("a broken install must not look loaded")
del sys.modules[{broken!r}]
agent.load_assistant()
assert client.get("/api/ready").json() == {{"status": "ready"}}
""")
    assert f"assistant_unavailable category=ModuleNotFoundError module={broken}" in result.stderr


def test_server_starts_the_warm_up():
    run("""
import time
from fastapi.testclient import TestClient
from app.main import app
from app.api import agent
with TestClient(app) as client:
    assert client.get("/api/health").status_code == 200
    deadline = time.monotonic() + 90
    while agent._assistant != "loaded":
        assert time.monotonic() < deadline and not agent.assistant_failed()
        time.sleep(0.05)
""")
