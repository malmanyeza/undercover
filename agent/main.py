"""The UnderCover Agent."""

import os
from typing import Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=60)


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME / CAIMEX_MODEL, or GPT-6 Luna by default."""
    base_url = (
        os.getenv("CAIMEX_BASE_URL")
        or os.getenv("OPENROUTER_BASE_URL")
        or OPENROUTER_BASE_URL
    )
    api_key = os.getenv("CAIMEX_API_KEY") or os.environ["OPENROUTER_API_KEY"]
    name = os.getenv("MODEL_NAME") or os.getenv("CAIMEX_MODEL")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=base_url,
        api_key=SecretStr(api_key),
        reasoning_effort=None if name else "low",
    )


class StepRecorder(BaseCallbackHandler):
    """Post each model reply to the backend as a step."""

    def __init__(self, claim_id: str, client):
        self.claim_id = claim_id
        self.client = client

    def on_llm_end(self, response, **kwargs) -> None:
        text = response.generations[0][0].text.strip()
        if text:
            self.client.post(
                f"/api/claims/{self.claim_id}/steps",
                json={"kind": "model", "content": text},
            )


def api_get(client, path: str) -> str:
    """GET a backend path and return its body, marking failures."""
    response = client.get(path)
    return (
        response.text
        if response.is_success
        else f"[{response.status_code}] {response.text}"
    )


def api_post(client, path: str, body: dict) -> str:
    """POST to a backend path and return its body, marking failures."""
    response = client.post(path, json=body)
    return (
        response.text
        if response.is_success
        else f"[{response.status_code}] {response.text}"
    )


def record_step(client, claim_id: str, content: str) -> None:
    """Post one tool step to the claim's step log."""
    client.post(
        f"/api/claims/{claim_id}/steps", json={"kind": "tool", "content": content}
    )


def tools_for(claim_id: str, client) -> list:
    """Build the agent's tools for one claim; each wraps one backend operation."""

    @tool
    def get_claim() -> str:
        """Read the claim: the customer's story, the items claimed and the documents."""
        result = api_get(client, f"/api/claims/{claim_id}")
        record_step(client, claim_id, f"get_claim -> {result[:300]}")
        return result

    @tool
    def get_policy(policy_id: str) -> str:
        """Read a policy by id: the plan, the trip and the travelers."""
        result = api_get(client, f"/api/policies/{policy_id}")
        record_step(client, claim_id, f"get_policy({policy_id}) -> {result[:300]}")
        return result

    @tool
    def get_customer_history(customer_id: str) -> str:
        """Read a customer's earlier claims by customer id, without contact details."""
        result = api_get(client, f"/api/customers/{customer_id}/history")
        record_step(
            client, claim_id, f"get_customer_history({customer_id}) -> {result[:300]}"
        )
        return result

    @tool
    def get_plan(plan: str) -> str:
        """Read a plan by name: its limits, waiting periods, deductible and add-ons."""
        result = api_get(client, f"/api/plans/{plan}")
        record_step(client, claim_id, f"get_plan({plan}) -> {result[:300]}")
        return result

    @tool
    def get_policy_wording() -> str:
        """Read the policy wording, the contract that decides the claim."""
        result = api_get(client, "/api/policy-wording")
        record_step(client, claim_id, f"get_policy_wording -> {result[:300]}")
        return result

    @tool
    def record_decision(
        decision: Literal["approve", "decline", "refer"],
        payout: float,
        reason: str,
        policy_section: str,
    ) -> str:
        """Record the decision, the payout, the reason and the policy section."""
        result = api_post(
            client,
            f"/api/claims/{claim_id}/decision",
            {
                "decision": decision,
                "payout": payout,
                "reason": reason,
                "policy_section": policy_section,
            },
        )
        record_step(
            client,
            claim_id,
            f"record_decision({decision}, ${payout:,.2f}) -> {result[:300]}",
        )
        return result

    @tool
    def pay_claim(amount: float) -> str:
        """Pay an approved claim its approved payout."""
        result = api_post(client, f"/api/claims/{claim_id}/payment", {"amount": amount})
        record_step(client, claim_id, f"pay_claim(${amount:,.2f}) -> {result[:300]}")
        return result

    return [
        get_claim,
        get_policy,
        get_customer_history,
        get_plan,
        get_policy_wording,
        record_decision,
        pay_claim,
    ]


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim and return its final reply."""
    with backend() as client:
        instructions = (
            client.get("/api/instructions").raise_for_status().json()["instructions"]
        )
        client.post(f"/api/claims/{claim_id}/start").raise_for_status()
        agent = create_agent(
            llm or model(),
            tools=tools_for(claim_id, client),
            system_prompt=instructions,
        )
        result = agent.invoke(
            {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
            config={
                "configurable": {"thread_id": thread_id},
                "callbacks": [StepRecorder(claim_id, client)],
            },
        )
        return result["messages"][-1].text


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    with backend() as client:
        claims = client.get("/api/claims").raise_for_status().json()
    return [c["claim_id"] for c in claims if c["status"] == "waiting"]
