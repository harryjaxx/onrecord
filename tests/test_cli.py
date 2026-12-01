import json

import pytest

from onrecord.cli import main

SOURCE = "we were quoted almost double by the other lot, so price is way too expensive"


@pytest.fixture
def project(tmp_path):
    (tmp_path / "sources").mkdir()
    (tmp_path / "extracts").mkdir()
    (tmp_path / "sources" / "call-1.txt").write_text(SOURCE, encoding="utf-8")
    (tmp_path / "extracts" / "call-1.json").write_text(json.dumps({"source_id": "call-1", "insights": [
        {"category": "objection", "insight": "Pricey", "quote": "we were quoted almost double"},
        {"category": "objection", "insight": "Pricey", "quote": "price is way too cheap really"},
    ]}), encoding="utf-8")
    return tmp_path


def test_check_fails_on_rejection_and_writes_json(project):
    out = project / "results.json"
    code = main(["check", str(project / "sources"), str(project / "extracts"), "--out", str(out)])
    assert code == 1
    data = json.loads(out.read_text())
    assert data["summary"]["rejected"] == 1
    assert [r["status"] for r in data["results"]] == ["verified", "rejected"]


def test_check_threshold(project):
    args = ["check", str(project / "sources"), str(project / "extracts")]
    assert main(args + ["--max-rejection-rate", "0.5"]) == 0


def test_broken_extract_returns_2(project, capsys):
    (project / "extracts" / "call-1.json").write_text("{nope", encoding="utf-8")
    assert main(["check", str(project / "sources"), str(project / "extracts")]) == 2
    assert "call-1.json" in capsys.readouterr().err


def test_report_writes_markdown(project):
    out = project / "report.md"
    code = main(["report", str(project / "sources"), str(project / "extracts"), "--out", str(out)])
    assert code == 0
    assert out.read_text().startswith("VOICE OF CUSTOMER · 1 sources · 2 quotes checked")


def test_schema_prints_json(capsys):
    assert main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out)["required"] == ["source_id", "insights"]


def test_demo(capsys):
    assert main(["demo"]) == 0
    assert capsys.readouterr().out.startswith("VOICE OF CUSTOMER")


def test_non_utf8_extract_returns_2(project):
    (project / "extracts" / "call-1.json").write_bytes(b'{"source_id": "call-1", "insights": [{"category": "objection", "insight": "caf\xe9", "quote": "x"}]}')
    assert main(["check", str(project / "sources"), str(project / "extracts")]) == 2


def test_missing_categories_file_returns_2(project):
    args = ["check", str(project / "sources"), str(project / "extracts"), "--categories", str(project / "nope.yaml")]
    assert main(args) == 2


def test_no_quotes_returns_2(project, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["check", str(project / "sources"), str(empty)]) == 2


def test_uppercase_json_suffix_loaded(project):
    (project / "extracts" / "call-1.json").rename(project / "extracts" / "call-1.JSON")
    assert main(["check", str(project / "sources"), str(project / "extracts"), "--max-rejection-rate", "1"]) == 0


def test_empty_source_warns(project, capsys):
    (project / "sources" / "blank.txt").write_text("   ", encoding="utf-8")
    main(["check", str(project / "sources"), str(project / "extracts")])
    assert "blank" in capsys.readouterr().err


def test_piping_into_head_is_quiet():
    import subprocess
    import sys
    from pathlib import Path

    exe = Path(sys.executable).parent / "onrecord"
    out = subprocess.run(
        f'"{exe}" demo | head -1', check=False, shell=True, capture_output=True, text=True
    )
    assert out.stdout.startswith("VOICE OF CUSTOMER")
    assert "BrokenPipeError" not in out.stderr


def test_mcp_subcommand_runs_the_server(monkeypatch):
    import onrecord.mcp_server as server

    seen = []
    monkeypatch.setattr(server, "main", lambda argv=None: seen.append(argv))
    assert main(["mcp", "--http", "--port", "9000"]) == 0
    assert seen == [["--http", "--port", "9000"]]
