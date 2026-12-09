import csv
import io

from src.export_service import BuildEvent, DeveloperDiagnostic, ReleaseOperation, render_csv


def test_report_rows_keep_workflow_kinds_and_columns():
    data = render_csv(
        [BuildEvent("b1", "main", "passed", 12)],
        [ReleaseOperation("r1", "prod", "promote", "lee")],
        [DeveloperDiagnostic("d1", "error", "Missing env var", "next")],
    )
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    assert [row["kind"] for row in rows] == ["build", "release", "diagnostic"]
    assert rows[0]["status"] == "passed"
    assert rows[2]["severity"] == "error"
