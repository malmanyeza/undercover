"""Rebuild the UnderCover database from data/."""

import json
from pathlib import Path

from backend import db

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

CLAIM_INSERT = """
INSERT INTO claims VALUES (
  ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'waiting'
)
"""
POLICY_INSERT = "INSERT INTO policies VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active')"
CUSTOMER_INSERT = "INSERT INTO customers VALUES (?, ?, ?, ?)"
PLAN_INSERT = "INSERT INTO plans VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
HANDLER_INSERT = "INSERT INTO handlers VALUES (?, ?, ?, ?)"


def seed(path: Path | None = None) -> None:
    """Rebuild the database at path from the files in data/."""
    conn = db.connect(path)
    try:
        conn.executescript(db.SCHEMA)
        plans_file = json.loads((DATA_DIR / "plans.json").read_text())
        handlers = json.loads((DATA_DIR / "handlers.json").read_text())
        customers = json.loads((DATA_DIR / "customers.json").read_text())
        policies = json.loads((DATA_DIR / "policies.json").read_text())
        claims = json.loads((DATA_DIR / "claims.json").read_text())
        conn.executemany(
            PLAN_INSERT,
            [
                (
                    p["plan"],
                    p["name"],
                    p["trip_cancellation_max"],
                    p["trip_delay_waiting_hours"],
                    p["trip_delay_max"],
                    p["baggage_delay_waiting_hours"],
                    p["baggage_delay_max"],
                    p["baggage_max"],
                    p["per_item_limit"],
                    p["passport_max"],
                    p["emergency_medical_max"],
                    p["deductible"],
                )
                for p in plans_file["plans"]
            ],
        )
        conn.executemany(
            HANDLER_INSERT,
            [
                (h["handler_id"], h["name"], h["role"], h["can_approve_over_limit"])
                for h in handlers
            ],
        )
        conn.executemany(
            CUSTOMER_INSERT,
            [
                (
                    c["customer_id"],
                    c["name"],
                    c["customer_since"],
                    json.dumps(c["previous_claims"]),
                )
                for c in customers
            ],
        )
        conn.executemany(
            POLICY_INSERT,
            [
                (
                    p["policy_id"],
                    p["customer_id"],
                    p["plan"],
                    json.dumps(p["add_ons"]),
                    p["purchased_on"],
                    p["sold_through"],
                    json.dumps(p["trip"]),
                    json.dumps(p["travelers"]),
                )
                for p in policies
            ],
        )
        conn.executemany(
            CLAIM_INSERT,
            [
                (
                    c["claim_id"],
                    c["policy_id"],
                    c["customer_id"],
                    c["claim_type"],
                    c["submitted_on"],
                    c["incident_date"],
                    c["incident_location"],
                    c["summary"],
                    c["story"],
                    json.dumps(c["items"]),
                    c["amount_claimed"],
                    json.dumps(c["documents"]),
                )
                for c in claims
            ],
        )
        for key in ["deductible_applies_to", "add_ons"]:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(plans_file[key])),
            )
        company = json.loads((DATA_DIR / "company.json").read_text())
        for key, value in company.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
        conn.commit()
    finally:
        conn.close()


def counts(path: Path | None = None) -> dict[str, int]:
    """Return the row count of each seeded table."""
    queries = {
        "claims": "SELECT COUNT(*) FROM claims",
        "policies": "SELECT COUNT(*) FROM policies",
        "customers": "SELECT COUNT(*) FROM customers",
        "plans": "SELECT COUNT(*) FROM plans",
        "handlers": "SELECT COUNT(*) FROM handlers",
    }
    conn = db.connect(path)
    try:
        return {
            table: conn.execute(query).fetchone()[0] for table, query in queries.items()
        }
    finally:
        conn.close()


if __name__ == "__main__":
    seed()
    seeded = counts()
    print(
        f"Loaded {seeded['claims']} claims, {seeded['policies']} policies, "
        f"{seeded['customers']} customers, {seeded['plans']} plans and "
        f"{seeded['handlers']} handlers."
    )
