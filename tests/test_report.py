from toolremask.report import build_markdown_report


def test_markdown_report_contains_method_table_and_error_breakdown():
    rows = [
        {"method": "vanilla", "error_type": "schema_error", "executable": False},
        {"method": "parser_remask", "error_type": "none", "executable": True},
    ]
    summary = {
        "vanilla": {"cases": 1, "executable_accuracy": 0.0, "repair_success_rate": 0.0},
        "parser_remask": {"cases": 1, "executable_accuracy": 1.0, "repair_success_rate": 1.0},
    }

    report = build_markdown_report(summary, rows)

    assert "| method | cases | executable_accuracy | repair_success_rate |" in report
    assert "| schema_error | 1 |" in report
    assert "parser_remask" in report
