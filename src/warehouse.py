from pathlib import Path

import duckdb

from .cleaner import clean


def usd(cents):
    return f"${(cents or 0)//100:,}.{(cents or 0)%100:02}"


def run(root=Path(".")):
    payments, sales = clean(root / "data", root / "low_confidence_pile.csv")
    lines = ["# Weekly reconciliation", ""]
    with duckdb.connect(str(root / "restaurant.duckdb")) as db:
        db.execute("BEGIN")
        for table, rows, extra in [
            ("payments", payments, ""),
            ("sales", sales, ", venue VARCHAR, item VARCHAR, category VARCHAR, confidence VARCHAR"),
        ]:
            db.execute(f"""CREATE OR REPLACE TABLE {table} (
                source VARCHAR, order_id VARCHAR, day DATE, cents BIGINT {extra},
                PRIMARY KEY (source, order_id))""")
            if rows:
                values = [list(row.model_dump().values()) for row in rows]
                placeholders = ",".join("?" for _ in values[0])
                db.executemany(f"INSERT INTO {table} VALUES ({placeholders})", values)
        db.execute(Path(__file__).with_name("pipeline.sql").read_text())
        weeks = db.sql("SELECT * FROM weekly ORDER BY week").fetchall()
        for week, pos, delivery, paired, pending, short, over in weeks:
            summary = (f"For the week of {week}, POS recorded {usd(pos)} and delivery recorded "
                       f"{usd(delivery)}. Across {paired} matched orders, delivery fell short by "
                       f"{usd(short)} and exceeded POS by {usd(over)} on other orders. "
                       f"{pending} orders need review before settlement.")
            print(summary)
            lines.extend([f"## Week of {week}", "", summary, ""])
        lines.extend(["## Exceptions", "", "| Order | POS venue | POS | Delivery | Status |",
                      "|---|---|---:|---:|---|"])
        for oid, venue, p, d, status in db.sql("""
            SELECT order_id, venue, pos, delivery, status FROM reconciliation
            WHERE gap <> 0 OR gap IS NULL ORDER BY order_id
        """).fetchall():
            if status == "matched":
                status = "shortfall" if p > d else "overage"
            lines.append(f"| {oid} | {venue or '—'} | {usd(p) if p is not None else '—'} "
                         f"| {usd(d) if d is not None else '—'} | {status} |")
        db.execute("COMMIT")
    (root / "weekly_report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    run()
