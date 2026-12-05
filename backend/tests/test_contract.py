import json
from pathlib import Path

from backend.seed import DATA_DIR

BACKEND_DIR = Path(__file__).resolve().parent.parent

SAMPLE_IDS = {
    "claim_id": "CLM-1001",
    "policy_id": "POL-2001",
    "customer_id": "CUS-3001",
    "plan": "premium",
}


def get_routes(schema) -> dict[str, list[dict]]:
    return {
        path: [op for method, op in ops.items() if method == "get"]
        for path, ops in schema["paths"].items()
    }


def fill_path(path: str) -> str:
    for name, value in SAMPLE_IDS.items():
        path = path.replace(f"{{{name}}}", value)
    return path


def test_every_route_has_operation_id_summary_and_required_inputs(client):
    schema = client.get("/openapi.json").json()
    for path, operations in get_routes(schema).items():
        for operation in operations:
            assert operation.get("operationId"), f"{path} has no operation_id"
            assert operation.get("summary"), f"{path} has no docstring summary"
            for parameter in operation.get("parameters", []):
                assert parameter["required"], f"{path} has an optional parameter"
            body = operation.get("requestBody")
            if body:
                body_schema = schema["components"]["schemas"][
                    body["content"]["application/json"]["schema"]["$ref"].split("/")[-1]
                ]
                assert set(body_schema.get("required", [])) == set(
                    body_schema.get("properties", {})
                ), f"{path} has an optional input"


def collect_keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {
            key for item in value.values() for key in collect_keys(item)
        }
    if isinstance(value, list):
        return {key for item in value for key in collect_keys(item)}
    return set()


def collect_strings(value) -> set[str]:
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return {text for item in value.values() for text in collect_strings(item)}
    if isinstance(value, list):
        return {text for item in value for text in collect_strings(item)}
    return set()


def served_texts() -> set[str]:
    """Every text the backend may legitimately serve, from the files it reads."""
    texts: set[str] = set()
    for name in [
        "claims.json",
        "policies.json",
        "customers.json",
        "plans.json",
        "handlers.json",
        "company.json",
        "policy_wording.md",
    ]:
        file = DATA_DIR / name
        if file.suffix == ".json":
            texts |= collect_strings(json.loads(file.read_text()))
        else:
            texts |= collect_strings(file.read_text())
    texts |= collect_strings((BACKEND_DIR / "instructions.md").read_text())
    return texts


def answer_texts() -> set[str]:
    """Long texts that exist only in the answer key, not in any served file."""
    texts: set[str] = set()
    for name in ["decisions.json", "held_out_decisions.json"]:
        texts |= collect_strings(json.loads((DATA_DIR / "evals" / name).read_text()))
    return {text for text in texts if len(text) >= 16} - served_texts()


def answer_keys() -> set[str]:
    keys: set[str] = set()
    for name in ["decisions.json", "held_out_decisions.json"]:
        keys |= collect_keys(json.loads((DATA_DIR / "evals" / name).read_text()))
    return keys


def test_answer_key_has_texts_of_its_own():
    """The check is real: the answer key holds text no served file holds."""
    assert len(answer_texts()) >= 25


def test_responses_never_leak_the_answer_key(client):
    schema = client.get("/openapi.json").json()
    product_fields = set(schema["components"]["schemas"]) | {
        property
        for model in schema["components"]["schemas"].values()
        for property in model.get("properties", {})
    }
    leaked_keys = answer_keys() - product_fields
    texts = answer_texts()
    checked = 0
    for path in get_routes(schema):
        response = client.get(fill_path(path))
        if response.status_code != 200:
            continue
        body = response.json()
        assert not (leaked_keys & collect_keys(body)), (
            f"{path} leaks an answer-key field"
        )
        body_text = json.dumps(body)
        for text in texts:
            assert text not in body_text, f"{path} leaks the answer key: {text[:60]!r}"
        checked += 1
    assert checked >= 8
