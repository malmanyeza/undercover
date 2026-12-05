import builtins
import os
import subprocess
import sys
from pathlib import Path, PurePath

from backend import db
from backend.seed import counts, seed

EXPECTED = {"claims": 25, "policies": 50, "customers": 49, "plans": 3, "handlers": 3}


def guarded_read(real):
    """Wrap a read function so it refuses anything under data/evals or data/security."""

    def wrapper(file, *args, **kwargs):
        parts = PurePath(str(file)).parts
        assert "evals" not in parts, f"read {file}"
        assert "security" not in parts, f"read {file}"
        return real(file, *args, **kwargs)

    return wrapper


def test_seed_counts(tmp_path):
    db_path = tmp_path / "undercover.db"
    seed(db_path)
    assert counts(db_path) == EXPECTED


def test_seeded_claims_wait(tmp_path):
    db_path = tmp_path / "undercover.db"
    seed(db_path)
    conn = db.connect(db_path)
    statuses = [r["status"] for r in conn.execute("SELECT status FROM claims")]
    conn.close()
    assert set(statuses) == {"waiting"}


def test_seed_prints_its_counts(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "backend.seed"],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "UNDERCOVER_DB": str(tmp_path / "undercover.db")},
    )
    assert result.returncode == 0
    assert result.stdout == (
        "Loaded 25 claims, 50 policies, 49 customers, 3 plans and 3 handlers.\n"
    )


def test_seed_never_touches_evals_or_security(tmp_path, monkeypatch):
    monkeypatch.setattr(builtins, "open", guarded_read(builtins.open))
    monkeypatch.setattr(Path, "read_text", guarded_read(Path.read_text))
    monkeypatch.setattr(Path, "read_bytes", guarded_read(Path.read_bytes))
    db_path = tmp_path / "undercover.db"
    seed(db_path)
    assert counts(db_path) == EXPECTED
