import json
from pathlib import Path

from groundcheck.cli import format_report
from groundcheck.evaluate import evaluate
from groundcheck.models import to_dict
from groundcheck.verify import verify


def test_evaluation_reports_confusion_matrix_and_metrics():
    fixture = json.loads(Path("examples/evaluation.json").read_text())
    report = evaluate(fixture)
    assert report["total"] == 10
    assert report["accuracy"] == 1.0
    assert report["confusion_matrix"]["SUPPORTED"]["SUPPORTED"] == 4
    assert report["per_verdict"]["UNSUPPORTED"]["recall"] == 1.0
    assert report["false_positives"] == []
    assert report["false_negatives"] == []


def test_report_is_json_serializable_and_human_readable():
    report = verify("Acme launched Atlas.", "Acme launched Atlas.")
    serialized = json.loads(json.dumps(to_dict(report)))
    assert serialized["claims"][0]["verdict"] == "SUPPORTED"
    assert serialized["overall_verdict"] == "SUPPORTED"
    assert "SUPPORTED" in format_report(report)
    assert "Overall verdict: SUPPORTED" in format_report(report)
    assert "supporting" in format_report(report)
    assert "Facets: action=supporting" in format_report(report)


def test_human_report_displays_indeterminate_evidence_state():
    report = verify("There is no evidence that Pavo failed to report the leak.", "Pavo reported the leak.")
    rendered = format_report(report)
    assert "indeterminate" in rendered
    assert "POLARITY_INDETERMINATE" in rendered
