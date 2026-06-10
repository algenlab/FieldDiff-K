import json

from toolremask.audit import audit_prediction_devices, find_paths_outside_root


def test_audit_prediction_devices_accepts_two_visible_devices(tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_text(json.dumps({"visible_devices": ["0", "1"]}) + "\n", encoding="utf-8")

    assert audit_prediction_devices(path) == []


def test_audit_prediction_devices_rejects_three_visible_devices(tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_text(json.dumps({"visible_devices": ["0", "1", "2"]}) + "\n", encoding="utf-8")

    failures = audit_prediction_devices(path)

    assert failures == ["line 1 uses 3 visible devices: ['0', '1', '2']"]


def test_find_paths_outside_root_reports_external_paths(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    inside = root / "results" / "x"
    outside = tmp_path / "outside" / "x"

    failures = find_paths_outside_root([inside, outside], root)

    assert failures == [str(outside.resolve())]
