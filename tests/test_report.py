from toolremask.report import build_markdown_report
import importlib.util
from pathlib import Path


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


def test_build_report_csv_accepts_methods_with_different_metric_keys(tmp_path):
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "build_report.py"
    spec = importlib.util.spec_from_file_location("build_report", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)

    output = tmp_path / "metrics.csv"
    module._write_csv(
        output,
        {
            "full_regen": {"cases": 2, "executable_accuracy": 0.5},
            "fielddiff_lite": {"cases": 2, "executable_accuracy": 1.0, "field_parse_success_rate": 0.75},
        },
    )

    text = output.read_text(encoding="utf-8")
    assert "field_parse_success_rate" in text.splitlines()[0]
    assert "fielddiff_lite" in text
