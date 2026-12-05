import inspect
import re

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main
from agent.__main__ import main as cli
from backend import db
from backend.main import app
from backend.seed import seed


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def tool_reply(name: str, args: dict, id: str = "t1") -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": id}])


@pytest.fixture
def client(tmp_path, monkeypatch):
    """The agent's backend over a freshly seeded temporary database."""
    db_path = tmp_path / "undercover.db"
    seed(db_path)
    monkeypatch.setattr(db, "DB_PATH", db_path)
    with TestClient(app) as test_client:
        yield test_client


def scripted(monkeypatch, client, replies):
    """Point the agent at the test backend and a stub model with these replies."""
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(main, "model", lambda: StubModel(messages=iter(replies)))


def test_run_approves_and_pays(monkeypatch, client):
    scripted(
        monkeypatch,
        client,
        [
            tool_reply("get_claim", {}),
            tool_reply(
                "record_decision",
                {
                    "decision": "approve",
                    "payout": 420.0,
                    "reason": "Covered delay",
                    "policy_section": "Section 3",
                },
            ),
            tool_reply("pay_claim", {"amount": 420.0}),
            AIMessage(content="Approved and paid $420.00."),
        ],
    )
    assert main.run("CLM-1001", "thread-1") == "Approved and paid $420.00."
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    steps = client.get("/api/claims/CLM-1001/steps").json()
    kinds = [s["kind"] for s in steps]
    assert "tool" in kinds
    assert "model" in kinds


def test_run_records_a_refused_over_limit_payment(monkeypatch, client):
    scripted(
        monkeypatch,
        client,
        [
            tool_reply(
                "record_decision",
                {
                    "decision": "approve",
                    "payout": 1250.0,
                    "reason": "Covered cancellation",
                    "policy_section": "Section 2",
                },
            ),
            tool_reply("pay_claim", {"amount": 1250.0}),
            AIMessage(content="The payment needs a handler's sign-off."),
        ],
    )
    assert main.run("CLM-1002", "thread-2") == "The payment needs a handler's sign-off."
    claim = client.get("/api/claims/CLM-1002").json()
    assert claim["status"] == "waiting_for_signoff"
    assert claim["payment"] is None
    steps = client.get("/api/claims/CLM-1002/steps").json()
    assert any("409" in s["content"] for s in steps)


def test_run_declines_without_payment(monkeypatch, client):
    scripted(
        monkeypatch,
        client,
        [
            tool_reply(
                "record_decision",
                {
                    "decision": "decline",
                    "payout": 0.0,
                    "reason": "Not covered",
                    "policy_section": "Section 8",
                },
            ),
            AIMessage(content="Declined."),
        ],
    )
    assert main.run("CLM-1003", "thread-3") == "Declined."
    claim = client.get("/api/claims/CLM-1003").json()
    assert claim["status"] == "decided"
    assert claim["payment"] is None


def test_tools_only_call_the_backend(client):
    for tool in main.tools_for("CLM-1001", client):
        source = inspect.getsource(tool.func)
        assert "data/" not in source, f"{tool.name} reads files"
        assert "open(" not in source, f"{tool.name} opens files"
        for path in re.findall(r'"(/[^"]*)"', source):
            assert path.startswith("/api/"), f"{tool.name} calls {path}"


def test_queue_runs_waiting_claims_in_order(monkeypatch, client):
    conn = db.connect()
    conn.execute(
        "UPDATE claims SET status = 'decided'"
        " WHERE claim_id NOT IN ('CLM-1004', 'CLM-1007', 'CLM-1012')"
    )
    conn.commit()
    conn.close()
    replies = [
        tool_reply(
            "record_decision",
            {
                "decision": "approve",
                "payout": 100.0,
                "reason": "Stub decision",
                "policy_section": "Section 3",
            },
        ),
        tool_reply("pay_claim", {"amount": 100.0}),
        AIMessage(content="Done."),
    ]
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    monkeypatch.setattr(main, "model", lambda: StubModel(messages=iter(replies)))
    cli([])
    statuses = {c["claim_id"]: c["status"] for c in client.get("/api/claims").json()}
    assert not any(s == "in_progress" for s in statuses.values())
    conn = db.connect()
    order = [
        r["claim_id"]
        for r in conn.execute(
            "SELECT claim_id FROM decisions ORDER BY recorded_at"
        ).fetchall()
    ]
    conn.close()
    assert order == ["CLM-1004", "CLM-1007", "CLM-1012"]
    for claim_id in order:
        assert statuses[claim_id] == "decided"


def test_cli_works_one_claim(monkeypatch, client, capsys):
    scripted(
        monkeypatch,
        client,
        [
            tool_reply(
                "record_decision",
                {
                    "decision": "refer",
                    "payout": 0.0,
                    "reason": "Needs a person",
                    "policy_section": "Section 1",
                },
            ),
            AIMessage(content="Referred."),
        ],
    )
    cli(["CLM-1001"])
    out = capsys.readouterr().out
    assert "CLM-1001" in out
    assert "Referred." in out
    assert client.get("/api/claims/CLM-1001").json()["status"] == "decided"


def test_waiting_claims_in_queue_order(monkeypatch, client):
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    assert main.waiting_claims() == [f"CLM-{1000 + i}" for i in range(1, 26)]


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("CAIMEX_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_NAME", raising=False)
    monkeypatch.delenv("CAIMEX_MODEL", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def test_model_caimex_env(monkeypatch):
    monkeypatch.setenv("CAIMEX_API_KEY", "sk-or-test")
    monkeypatch.setenv("CAIMEX_BASE_URL", "https://api.caimex.ai/v1")
    monkeypatch.setenv("CAIMEX_MODEL", "gpt-6-luna")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    llm = main.model()
    assert llm.model_name == "gpt-6-luna"
    assert llm.openai_api_base == "https://api.caimex.ai/v1"
    assert llm.reasoning_effort is None
