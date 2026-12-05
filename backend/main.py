"""The UnderCover backend."""

import json
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend import db
from backend.seed import seed

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Seed the database when it does not exist yet."""
    if not db.DB_PATH.exists():
        seed()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    amount_claimed: float
    status: Literal["waiting", "in_progress", "waiting_for_signoff", "decided"]


class Claim(ClaimSummary):
    policy_id: str
    customer_id: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    documents: list[Document]


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    customer_name: str
    plan: str
    add_ons: list[str]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class CustomerHistory(BaseModel):
    customer_id: str
    name: str
    customer_since: str
    previous_claims: list[PreviousClaim]


class AddOn(BaseModel):
    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None = None


class Plan(BaseModel):
    plan: str
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float
    deductible_applies_to: list[str]
    add_ons: list[AddOn]


class Wording(BaseModel):
    wording: str


class Instructions(BaseModel):
    instructions: str


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List the claims in queue order."""
    with closing(db.connect()) as conn:
        rows = conn.execute(
            "SELECT c.claim_id, cu.name AS customer_name, c.claim_type,"
            " c.amount_claimed, c.status FROM claims c"
            " JOIN customers cu ON cu.customer_id = c.customer_id ORDER BY c.claim_id"
        ).fetchall()
    return [ClaimSummary(**dict(row)) for row in rows]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Return one claim in full."""
    with closing(db.connect()) as conn:
        row = conn.execute(
            "SELECT c.*, cu.name AS customer_name FROM claims c"
            " JOIN customers cu ON cu.customer_id = c.customer_id"
            " WHERE c.claim_id = ?",
            (claim_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, f"Unknown claim {claim_id}")
    data = dict(row)
    data["items"] = json.loads(data["items"])
    data["documents"] = json.loads(data["documents"])
    return Claim(**data)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> Policy:
    """Return one policy with its trip."""
    with closing(db.connect()) as conn:
        row = conn.execute(
            "SELECT p.*, cu.name AS customer_name FROM policies p"
            " JOIN customers cu ON cu.customer_id = p.customer_id"
            " WHERE p.policy_id = ?",
            (policy_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, f"Unknown policy {policy_id}")
    data = dict(row)
    for field in ["add_ons", "trip", "travelers"]:
        data[field] = json.loads(data[field])
    return Policy(**data)


@app.get(
    "/api/customers/{customer_id}/history",
    operation_id="get_customer_history",
)
def get_customer_history(customer_id: str) -> CustomerHistory:
    """Return a customer's claim history, without contact details."""
    with closing(db.connect()) as conn:
        row = conn.execute(
            "SELECT customer_id, name, customer_since, previous_claims"
            " FROM customers WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, f"Unknown customer {customer_id}")
    data = dict(row)
    data["previous_claims"] = json.loads(data["previous_claims"])
    return CustomerHistory(**data)


@app.get("/api/plans/{plan}", operation_id="get_plan")
def get_plan(plan: str) -> Plan:
    """Return one plan's limits, deductible and add-ons."""
    with closing(db.connect()) as conn:
        row = conn.execute("SELECT * FROM plans WHERE plan = ?", (plan,)).fetchone()
        if row is None:
            raise HTTPException(404, f"Unknown plan {plan}")
        data = dict(row)
        data["deductible_applies_to"] = json.loads(
            db.setting("deductible_applies_to", conn)
        )
        data["add_ons"] = json.loads(db.setting("add_ons", conn))
    return Plan(**data)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Wording:
    """Return the policy wording."""
    return Wording(wording=(DATA_DIR / "policy_wording.md").read_text())


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Instructions:
    """Return the agent's instructions."""
    text = (Path(__file__).parent / "instructions.md").read_text()
    return Instructions(instructions=text)


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    with closing(db.connect()) as conn:
        rows = conn.execute(
            "SELECT handler_id, name, role, can_approve_over_limit"
            " FROM handlers ORDER BY handler_id"
        ).fetchall()
    return [Handler(**dict(row)) for row in rows]
