import csv
from decimal import Decimal

import duckdb
import pytest
from pydantic import ValidationError

from data.generate_messy_data import generate
from src.entity_matcher import match
from src.schemas import Sale
from src.warehouse import run


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_metrics(capsys):
    labels = [
        ("Joe’s Pizza Main Street", "12 Main St", "Joe's Pizza - Main St"),
        (" Joes Pizza West ", "94 West Road", "Joe's Pizza - West"),
        ("Harbour Grill", "7 Bay Ave.", "Harbor Grill"),
        ("Harbor Gril", "7 BAY AVENUE", "Harbor Grill"),
        ("Harbor Grill", "8 Bay Ave", None),
        ("Joes Pizza South", "94 West Rd", None),
        ("Burger Hut", "12 Main St", None),
        ("Joe's Pizza West", "", None),
    ]
    results = [(match(n, a).venue, target) for n, a, target in labels]
    tp = sum(pred == target and target is not None for pred, target in results)
    accuracy = sum(pred == target for pred, target in results) / len(results)
    precision = tp / sum(pred is not None for pred, _ in results)
    recall = tp / sum(target is not None for _, target in results)
    print(f"Venue accuracy={accuracy:.1%} precision={precision:.1%} recall={recall:.1%}")
    output = capsys.readouterr().out
    print(output, end="")
    assert "accuracy=" in output and "precision=" in output
    assert accuracy == precision == recall == 1


@pytest.fixture
def sample(tmp_path):
    generate(tmp_path / "data")
    run(tmp_path)
    return tmp_path


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_reconcile(sample):
    run(sample)
    with duckdb.connect(str(sample / "restaurant.duckdb")) as db:
        for source, column in [("pos", "pos"), ("delivery_app", "delivery")]:
            raw = rows(sample / "data" / f"{source}_exports.csv")
            expected = {r["order_id"]: int(Decimal(r["total"]) * 100) for r in raw}
            actual = db.sql(f"SELECT order_id, {column} FROM reconciliation").fetchall()
            assert len(actual) == len(raw) == 50
            assert dict(actual) == expected
            assert db.sql(f"SELECT sum({column}) FROM weekly").fetchone()[0] == sum(expected.values())
        assert db.sql("SELECT paired, pending, shortfall, overage FROM weekly").fetchall() == [
            (46, 4, 400, 50)]
        assert db.sql("SELECT DISTINCT item FROM sales WHERE category='Beverage'").fetchall() == [
            ("Coke 330ml",)]
    report = (sample / "weekly_report.md").read_text()
    assert report.splitlines()[4].count(". ") == 2
    assert "ORD-1003" in report and "$4.00" in report


def test_quarantine(sample):
    held = rows(sample / "low_confidence_pile.csv")
    assert len(held) == 4
    assert all(r["confidence"] == "low" for r in held)
    assert held[-1]["review"].endswith("mock possible")
    ids = {(r["source"], r["order_id"]) for r in held}
    assert ids == {("delivery_app", f"ORD-{i}") for i in (1006, 1019, 1027, 1046)}
    with duckdb.connect(str(sample / "restaurant.duckdb")) as db:
        assert set(db.sql("SELECT source, order_id FROM payments EXCEPT SELECT source, order_id FROM sales").fetchall()) == ids
        assert db.sql("SELECT count(*) FROM reconciliation WHERE status='quarantined' AND gap IS NULL").fetchone() == (4,)


def test_bad_money(tmp_path):
    generate(tmp_path / "data")
    path = tmp_path / "data/pos_exports.csv"
    path.write_text(path.read_text().replace("10.95", "10.955", 1))
    with pytest.raises(ValueError, match="Invalid total"):
        run(tmp_path)


def test_taxonomy():
    from datetime import date
    with pytest.raises(ValidationError, match="category"):
        Sale(source="pos", order_id="1", day=date.today(), cents=100, venue="Cafe",
             item="Tea", category="Drink", confidence="high")


def test_missing_counterpart(tmp_path):
    generate(tmp_path / "data")
    path = tmp_path / "data/delivery_app_exports.csv"
    header, _, *rest = path.read_text().splitlines()
    path.write_text("\n".join([header, *rest]))
    run(tmp_path)
    with duckdb.connect(str(tmp_path / "restaurant.duckdb")) as db:
        assert db.sql("SELECT pos, delivery, gap FROM reconciliation WHERE status='missing'").fetchall() == [(1095, None, None)]


def test_duplicate_order_fails(tmp_path):
    generate(tmp_path / "data")
    path = tmp_path / "data/pos_exports.csv"
    path.write_text(path.read_text().replace("ORD-1001", "ORD-1000"))
    with pytest.raises(duckdb.ConstraintException):
        run(tmp_path)
