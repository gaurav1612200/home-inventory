from pathlib import Path

from home_inventory.cli import main


def test_cli_demo_report_export(tmp_path: Path, monkeypatch):
    db = tmp_path / "cli.db"
    export = tmp_path / "e.csv"
    assert main(["--db", str(db), "demo"]) == 0
    assert main(["--db", str(db), "list"]) == 0
    assert main(["--db", str(db), "search", "batter"]) == 0
    assert main(["--db", str(db), "low-stock"]) == 0
    assert main(["--db", str(db), "report"]) == 0
    assert main(["--db", str(db), "export", str(export)]) == 0
    assert export.exists()
    assert main(["--db", str(db), "adjust", "AA batteries", "-1"]) == 0
    assert main(["--db", str(db), "set-qty", "LED bulbs 9W", "10"]) == 0
    assert main(["--db", str(db), "get", "First-aid kit", "-v"]) == 0
    # remove with --yes
    assert main(["--db", str(db), "remove", "Printer paper A4", "--yes"]) == 0
    assert main(["--db", str(db), "get", "Printer paper A4"]) == 1


def test_cli_add_duplicate_fails(tmp_path: Path):
    db = tmp_path / "d.db"
    assert main(["--db", str(db), "add", "Tape", "--qty", "3"]) == 0
    assert main(["--db", str(db), "add", "Tape"]) == 1
