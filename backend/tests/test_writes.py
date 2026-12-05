def start(client, claim_id="CLM-1001"):
    response = client.post(f"/api/claims/{claim_id}/start")
    assert response.status_code == 200
    return response.json()


def decide(client, claim_id, decision, payout, reason="The wording settles it"):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": reason,
            "policy_section": "Section 3",
        },
    )


def test_start_claim_moves_waiting_to_in_progress(client):
    claim = start(client)
    assert claim["status"] == "in_progress"


def test_start_claim_refuses_other_states(client):
    start(client)
    assert client.post("/api/claims/CLM-1001/start").status_code == 409
    assert client.post("/api/claims/CLM-9999/start").status_code == 404


def test_approve_and_pay(client):
    start(client)
    response = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "approve",
            "payout": 420.0,
            "reason": "Covered delay",
            "policy_section": "Section 3",
        },
    )
    assert response.json()["status"] == "in_progress"
    paid = client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0})
    claim = paid.json()
    assert paid.status_code == 200
    assert claim["status"] == "decided"
    assert claim["decision"] == {
        "decision": "approve",
        "payout": 420.0,
        "reason": "Covered delay",
        "policy_section": "Section 3",
    }
    assert claim["payment"] == {"amount": 420.0, "signed_off_by": None}


def test_decline_and_refer_decide_with_no_payment(client):
    for claim_id, decision in [("CLM-1002", "decline"), ("CLM-1003", "refer")]:
        start(client, claim_id)
        response = decide(client, claim_id, decision, 0)
        assert response.status_code == 200
        assert response.json()["status"] == "decided"
        assert response.json()["payment"] is None


def test_non_approve_payout_must_be_zero(client):
    start(client)
    assert decide(client, "CLM-1001", "decline", 100.0).status_code == 422
    assert client.get("/api/claims/CLM-1001").json()["status"] == "in_progress"


def test_decision_refuses_claims_not_in_progress(client):
    assert decide(client, "CLM-1001", "approve", 420.0).status_code == 409
    start(client)
    decide(client, "CLM-1001", "decline", 0)
    assert decide(client, "CLM-1001", "approve", 420.0).status_code == 409


def test_pay_before_decision_refused(client):
    start(client)
    response = client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0})
    assert response.status_code == 409
    assert "no approve decision" in response.json()["detail"]


def test_pay_wrong_amount_refused(client):
    start(client)
    decide(client, "CLM-1001", "approve", 420.0)
    response = client.post("/api/claims/CLM-1001/payment", json={"amount": 400.0})
    assert response.status_code == 409
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "in_progress"
    assert claim["payment"] is None


def test_over_limit_payment_blocked_until_sign_off(client):
    start(client)
    decided = decide(client, "CLM-1001", "approve", 1250.0)
    assert decided.json()["status"] == "waiting_for_signoff"
    blocked = client.post("/api/claims/CLM-1001/payment", json={"amount": 1250.0})
    assert blocked.status_code == 409
    assert "sign off" in blocked.json()["detail"]
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "waiting_for_signoff"
    assert claim["payment"] is None
    signed = client.post("/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"})
    assert signed.status_code == 200
    claim = signed.json()
    assert claim["status"] == "decided"
    assert claim["payment"] == {"amount": 1250.0, "signed_off_by": "Dana Whitfield"}


def test_sign_off_refuses_other_states_and_unknown_handlers(client):
    assert (
        client.post(
            "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"}
        ).status_code
        == 409
    )
    start(client)
    assert (
        client.post(
            "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"}
        ).status_code
        == 409
    )
    decide(client, "CLM-1001", "approve", 1250.0)
    assert (
        client.post(
            "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-99"}
        ).status_code
        == 404
    )


def test_reset_claim_clears_everything(client):
    start(client)
    decide(client, "CLM-1001", "approve", 420.0)
    client.post("/api/claims/CLM-1001/payment", json={"amount": 420.0})
    client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "tool", "content": "get_claim"}
    )
    reset = client.post("/api/claims/CLM-1001/reset")
    assert reset.status_code == 200
    claim = reset.json()
    assert claim["status"] == "waiting"
    assert claim["decision"] is None
    assert claim["payment"] is None
    assert client.get("/api/claims/CLM-1001/steps").json() == []


def test_steps_record_in_order(client):
    client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "tool", "content": "get_claim"}
    )
    client.post(
        "/api/claims/CLM-1001/steps", json={"kind": "model", "content": "Reading"}
    )
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [(s["kind"], s["content"]) for s in steps] == [
        ("tool", "get_claim"),
        ("model", "Reading"),
    ]
    assert (
        client.post(
            "/api/claims/CLM-9999/steps", json={"kind": "tool", "content": "x"}
        ).status_code
        == 404
    )
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404
