"""The UnderCover database: SQLite, seeded from data/."""

import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.environ.get("UNDERCOVER_DB", Path(__file__).parent / "undercover.db"))

SCHEMA = """
DROP TABLE IF EXISTS steps;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS decisions;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS policies;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS plans;
DROP TABLE IF EXISTS handlers;
DROP TABLE IF EXISTS settings;
CREATE TABLE claims (
  claim_id TEXT PRIMARY KEY,
  policy_id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  claim_type TEXT NOT NULL,
  submitted_on TEXT NOT NULL,
  incident_date TEXT NOT NULL,
  incident_location TEXT NOT NULL,
  summary TEXT NOT NULL,
  story TEXT NOT NULL,
  items TEXT NOT NULL,
  amount_claimed REAL NOT NULL,
  documents TEXT NOT NULL,
  status TEXT NOT NULL
);
CREATE TABLE policies (
  policy_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  plan TEXT NOT NULL,
  add_ons TEXT NOT NULL,
  purchased_on TEXT NOT NULL,
  sold_through TEXT NOT NULL,
  trip TEXT NOT NULL,
  travelers TEXT NOT NULL,
  status TEXT NOT NULL
);
CREATE TABLE customers (
  customer_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  customer_since TEXT NOT NULL,
  previous_claims TEXT NOT NULL
);
CREATE TABLE plans (
  plan TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  trip_cancellation_max REAL NOT NULL,
  trip_delay_waiting_hours INTEGER NOT NULL,
  trip_delay_max REAL NOT NULL,
  baggage_delay_waiting_hours INTEGER NOT NULL,
  baggage_delay_max REAL NOT NULL,
  baggage_max REAL NOT NULL,
  per_item_limit REAL NOT NULL,
  passport_max REAL NOT NULL,
  emergency_medical_max REAL NOT NULL,
  deductible REAL NOT NULL
);
CREATE TABLE handlers (
  handler_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  role TEXT NOT NULL,
  can_approve_over_limit INTEGER NOT NULL
);
CREATE TABLE decisions (
  claim_id TEXT PRIMARY KEY REFERENCES claims(claim_id),
  decision TEXT NOT NULL,
  payout REAL NOT NULL,
  reason TEXT NOT NULL,
  policy_section TEXT NOT NULL,
  recorded_at TEXT NOT NULL
);
CREATE TABLE payments (
  claim_id TEXT PRIMARY KEY REFERENCES claims(claim_id),
  amount REAL NOT NULL,
  signed_off_by TEXT,
  paid_at TEXT NOT NULL
);
CREATE TABLE steps (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  claim_id TEXT NOT NULL REFERENCES claims(claim_id),
  kind TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    """Open a connection to the database with dict-style rows."""
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def setting(key: str, conn: sqlite3.Connection) -> str:
    """Return one setting value by key."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        raise KeyError(f"No setting named {key}")
    return row["value"]
