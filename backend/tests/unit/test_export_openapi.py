from pathlib import Path

import yaml

from cricinsights.entrypoints.cli.export_openapi import main


def test_export_writes_valid_yaml(tmp_path: Path) -> None:
    out = tmp_path / "openapi.yaml"
    assert main(["export_openapi", str(out)]) == 0
    schema = yaml.safe_load(out.read_text(encoding="utf-8"))
    assert schema["info"]["title"] == "Cricket Live Insights"
    assert "/api/v1/matches/{match_id}/scorecard" in schema["paths"]
