from scripts.prepare_nexusraven_call_list_pool import (
    _make_ref_compatible_schema,
    _parse_call_expressions,
    _prune_schema_for_calls,
    _schema_from_signature,
)


def test_parse_call_expressions_flattens_nested_dependency_refs():
    calls, nested_edges = _parse_call_expressions(["outer(inner('x'), limit=2)"])

    assert nested_edges == 1
    assert calls == [
        {"name": "inner", "arguments": {"arg0": "x"}},
        {"name": "outer", "arguments": {"arg0": {"ref_call": 0}, "limit": 2}},
    ]


def test_schema_from_signature_adds_positional_aliases():
    schema = _schema_from_signature("vt_get_report(domain: str, x_apikey: str)", "Fetch report")

    assert schema["name"] == "vt_get_report"
    assert schema["parameters"]["required"] == []
    assert schema["parameters"]["properties"]["domain"]["type"] == "string"
    assert schema["parameters"]["properties"]["x_apikey"]["type"] == "string"
    assert schema["parameters"]["properties"]["arg0"]["type"] == "string"
    assert schema["parameters"]["properties"]["arg1"]["type"] == "string"


def test_schema_from_signature_falls_back_to_description_args():
    schema = _schema_from_signature(
        "vt_get_ip_address_report",
        """
        Args:
        - ip: string, required, IP address
        - x-apikey: string, required, Your API key
        """,
    )

    assert schema["name"] == "vt_get_ip_address_report"
    assert schema["parameters"]["properties"]["ip"]["type"] == "string"
    assert schema["parameters"]["properties"]["x_apikey"]["type"] == "string"
    assert schema["parameters"]["properties"]["arg0"]["type"] == "string"
    assert schema["parameters"]["properties"]["arg1"]["type"] == "string"


def test_make_ref_compatible_schema_allows_nested_ref_objects():
    schema = _schema_from_signature("summarize_votes(votes: list)", "Summarize votes")
    converted = _make_ref_compatible_schema({"functions": [schema]})
    votes_type = converted["functions"][0]["parameters"]["properties"]["votes"]["type"]

    assert votes_type == ["array", "object"]


def test_prune_schema_keeps_gold_functions_and_deterministic_distractors():
    schema = {
        "functions": [
            {"name": "a"},
            {"name": "b"},
            {"name": "c"},
            {"name": "d"},
        ],
        "metadata": {"supports_ref_call": True},
    }
    calls = [{"name": "c", "arguments": {}}, {"name": "a", "arguments": {}}]

    pruned = _prune_schema_for_calls(schema, calls, max_functions=3)

    assert [function["name"] for function in pruned["functions"]] == ["a", "c", "b"]
    assert pruned["metadata"]["supports_ref_call"] is True
