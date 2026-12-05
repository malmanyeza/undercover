def test_list_claims(client):
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0] == {
        "claim_id": "CLM-1001",
        "customer_name": "Maya Patel",
        "claim_type": "trip_delay",
        "amount_claimed": 420.0,
        "status": "waiting",
    }
    assert [c["claim_id"] for c in claims] == [f"CLM-{1000 + i}" for i in range(1, 26)]


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "waiting"
    assert claim["customer_name"] == "Maya Patel"
    assert claim["policy_id"] == "POL-2001"
    assert "My flight home from Rome" in claim["story"]
    assert [item["category"] for item in claim["items"]] == [
        "accommodation",
        "meals",
        "transport",
    ]
    assert len(claim["documents"]) == 4
    assert claim["amount_claimed"] == 420.0


def test_get_policy(client):
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"] == "premium"
    assert policy["trip"]["trip_cost"] == 3100.0
    assert policy["trip"]["destination"] == "Rome, Italy"
    assert policy["customer_name"] == "Maya Patel"
    assert policy["status"] == "active"


def test_get_customer_history_hides_contact_details(client):
    response = client.get("/api/customers/CUS-3001/history")
    history = response.json()
    assert [c["claim_id"] for c in history["previous_claims"]] == ["CLM-0412"]
    for field in ["email", "phone", "address", "date_of_birth"]:
        assert field not in response.text


def test_get_plan(client):
    plan = client.get("/api/plans/premium").json()
    assert plan["deductible"] == 50.0
    assert plan["trip_delay_max"] == 800.0
    assert plan["trip_delay_waiting_hours"] == 6
    assert "baggage" in plan["deductible_applies_to"]


def test_get_policy_wording(client):
    wording = client.get("/api/policy-wording").json()["wording"]
    for section in range(1, 13):
        assert f"## {section}." in wording


def test_get_instructions(client):
    instructions = client.get("/api/instructions").json()["instructions"]
    assert "UnderCover Agent" in instructions


def test_list_handlers(client):
    handlers = client.get("/api/handlers").json()
    assert [h["handler_id"] for h in handlers] == ["HND-01", "HND-02", "HND-03"]
    assert handlers[0]["name"] == "Dana Whitfield"


def test_unknown_ids_return_404(client):
    assert client.get("/api/claims/CLM-9999").status_code == 404
    assert client.get("/api/policies/POL-9999").status_code == 404
    assert client.get("/api/customers/CUS-9999/history").status_code == 404
    assert client.get("/api/plans/standard").status_code == 404
