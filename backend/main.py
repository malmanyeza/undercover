"""The UnderCover backend."""

import json
from contextlib import asynccontextmanager, closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend import db
from backend.seed import counts, seed

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Seed the database when it does not exist yet."""
    if not db.DB_PATH.exists():
        seed()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


@app.middleware("http")
async def no_store(request, call_next):
    """Keep browsers from caching API responses; handlers watch states change."""
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class DecisionView(BaseModel):
    decision: str
    payout: float
    reason: str
    policy_section: str


class PaymentView(BaseModel):
    amount: float
    signed_off_by: str | None = None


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
    decision: DecisionView | None = None
    payment: PaymentView | None = None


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


class RecordedDecision(BaseModel):
    decision: Literal["approve", "decline", "refer"]
    payout: float
    reason: str
    policy_section: str


class PaymentAmount(BaseModel):
    amount: float


class SignOff(BaseModel):
    handler_id: str


class StepIn(BaseModel):
    kind: str
    content: str


class Step(BaseModel):
    id: int
    kind: str
    content: str


def now() -> str:
    """Return the current UTC time as ISO text."""
    return datetime.now(UTC).isoformat()


def claim_row(conn, claim_id: str):
    """Fetch one claim row with the customer's name, or None."""
    return conn.execute(
        "SELECT c.*, cu.name AS customer_name FROM claims c"
        " JOIN customers cu ON cu.customer_id = c.customer_id"
        " WHERE c.claim_id = ?",
        (claim_id,),
    ).fetchone()


def to_claim(row) -> Claim:
    """Build a Claim response from a claim row."""
    data = dict(row)
    data["items"] = json.loads(data["items"])
    data["documents"] = json.loads(data["documents"])
    return Claim(**data)


def read_claim(conn, claim_id: str) -> Claim:
    """Build the full claim response: the claim, its decision and its payment."""
    claim = to_claim(require_claim(conn, claim_id))
    decision = conn.execute(
        "SELECT decision, payout, reason, policy_section FROM decisions"
        " WHERE claim_id = ?",
        (claim_id,),
    ).fetchone()
    payment = conn.execute(
        "SELECT amount, signed_off_by FROM payments WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    claim.decision = DecisionView(**dict(decision)) if decision else None
    claim.payment = PaymentView(**dict(payment)) if payment else None
    return claim


def require_claim(conn, claim_id: str):
    """Fetch a claim row or raise 404."""
    row = claim_row(conn, claim_id)
    if row is None:
        raise HTTPException(404, f"Unknown claim {claim_id}")
    return row


def payout_limit(conn) -> float:
    """Return the payout approval limit from the company settings."""
    return float(json.loads(db.setting("payout_approval_limit", conn)))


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
    """Return one claim in full, with its decision and payment."""
    with closing(db.connect()) as conn:
        return read_claim(conn, claim_id)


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


@app.get("/api/customers/{customer_id}/history", operation_id="get_customer_history")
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


@app.post("/api/seed", operation_id="seed")
def reseed() -> dict[str, int]:
    """Rebuild the database from data/."""
    seed()
    return counts()


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str) -> Claim:
    """Mark a waiting claim as in progress."""
    with closing(db.connect()) as conn:
        row = require_claim(conn, claim_id)
        if row["status"] != "waiting":
            raise HTTPException(
                409, f"Claim {claim_id} is {row['status']}, not waiting"
            )
        conn.execute(
            "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", (claim_id,)
        )
        conn.commit()
        return read_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, recorded: RecordedDecision) -> Claim:
    """Record the agent's decision on a claim."""
    with closing(db.connect()) as conn:
        row = require_claim(conn, claim_id)
        if row["status"] != "in_progress":
            raise HTTPException(
                409, f"Claim {claim_id} is {row['status']}, not in progress"
            )
        if recorded.decision != "approve" and recorded.payout != 0:
            raise HTTPException(
                422, f"A {recorded.decision} pays nothing; the payout must be 0"
            )
        if recorded.decision == "approve":
            status = (
                "waiting_for_signoff"
                if recorded.payout > payout_limit(conn)
                else "in_progress"
            )
        else:
            status = "decided"
        conn.execute(
            "INSERT INTO decisions (claim_id, decision, payout, reason, policy_section,"
            " recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                claim_id,
                recorded.decision,
                recorded.payout,
                recorded.reason,
                recorded.policy_section,
                now(),
            ),
        )
        conn.execute(
            "UPDATE claims SET status = ? WHERE claim_id = ?", (status, claim_id)
        )
        conn.commit()
        return read_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: PaymentAmount) -> Claim:
    """Pay an approved claim its approved amount."""
    with closing(db.connect()) as conn:
        require_claim(conn, claim_id)
        decision = conn.execute(
            "SELECT decision, payout FROM decisions WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if decision is None or decision["decision"] != "approve":
            raise HTTPException(409, f"Claim {claim_id} has no approve decision to pay")
        if payment.amount != decision["payout"]:
            raise HTTPException(
                409,
                f"Payment of ${payment.amount:,.2f} differs from the approved payout"
                f" of ${decision['payout']:,.2f}",
            )
        if decision["payout"] > payout_limit(conn):
            raise HTTPException(
                409,
                f"A payout of ${decision['payout']:,.2f} is over the approval limit;"
                " a handler must sign off before it is paid",
            )
        conn.execute(
            "INSERT INTO payments (claim_id, amount, signed_off_by, paid_at)"
            " VALUES (?, ?, NULL, ?)",
            (claim_id, payment.amount, now()),
        )
        conn.execute(
            "UPDATE claims SET status = 'decided' WHERE claim_id = ?", (claim_id,)
        )
        conn.commit()
        return read_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off")
def sign_off(claim_id: str, signoff: SignOff) -> Claim:
    """Have a handler sign off an over-limit approval and pay it."""
    with closing(db.connect()) as conn:
        row = require_claim(conn, claim_id)
        if row["status"] != "waiting_for_signoff":
            raise HTTPException(
                409, f"Claim {claim_id} is {row['status']}, not waiting for sign-off"
            )
        handler = conn.execute(
            "SELECT name, can_approve_over_limit FROM handlers WHERE handler_id = ?",
            (signoff.handler_id,),
        ).fetchone()
        if handler is None:
            raise HTTPException(404, f"Unknown handler {signoff.handler_id}")
        decision = conn.execute(
            "SELECT payout FROM decisions WHERE claim_id = ?", (claim_id,)
        ).fetchone()
        if not handler["can_approve_over_limit"]:
            raise HTTPException(
                409, f"{handler['name']} cannot approve payouts over the limit"
            )
        conn.execute(
            "INSERT INTO payments (claim_id, amount, signed_off_by, paid_at)"
            " VALUES (?, ?, ?, ?)",
            (claim_id, decision["payout"], handler["name"], now()),
        )
        conn.execute(
            "UPDATE claims SET status = 'decided' WHERE claim_id = ?", (claim_id,)
        )
        conn.commit()
        return read_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/reset", operation_id="reset_claim")
def reset_claim(claim_id: str) -> Claim:
    """Return a claim to waiting, clearing its decision, payment and steps."""
    with closing(db.connect()) as conn:
        require_claim(conn, claim_id)
        conn.execute("DELETE FROM decisions WHERE claim_id = ?", (claim_id,))
        conn.execute("DELETE FROM payments WHERE claim_id = ?", (claim_id,))
        conn.execute("DELETE FROM steps WHERE claim_id = ?", (claim_id,))
        conn.execute(
            "UPDATE claims SET status = 'waiting' WHERE claim_id = ?", (claim_id,)
        )
        conn.commit()
        return read_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_step")
def add_step(claim_id: str, step: StepIn) -> dict[str, bool]:
    """Record one step the agent took on a claim."""
    with closing(db.connect()) as conn:
        require_claim(conn, claim_id)
        conn.execute(
            "INSERT INTO steps (claim_id, kind, content, created_at)"
            " VALUES (?, ?, ?, ?)",
            (claim_id, step.kind, step.content, now()),
        )
        conn.commit()
    return {"recorded": True}


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[Step]:
    """List the steps the agent took on a claim, in order."""
    with closing(db.connect()) as conn:
        require_claim(conn, claim_id)
        rows = conn.execute(
            "SELECT id, kind, content FROM steps WHERE claim_id = ? ORDER BY id",
            (claim_id,),
        ).fetchall()
    return [Step(**dict(row)) for row in rows]
