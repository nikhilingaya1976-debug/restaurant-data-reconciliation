import csv
import re
from datetime import date
from decimal import Decimal

from rapidfuzz import fuzz, process

from .entity_matcher import match, normalize
from .schemas import Payment, Sale

MENU = {"Chicken Burger": "Entree", "Fries": "Side", "Coke 330ml": "Beverage",
        "Brownie": "Dessert", "Delivery Fee": "Fee", "Margherita": "Entree"}
ALIASES = {"coca cola can": "Coke 330ml", "delivery charge": "Delivery Fee"}
FIELDS = ["order_id", "day", "restaurant", "address", "item", "total"]


def clean(folder, output):
    payments, sales, held = [], [], []
    for source in ("pos", "delivery_app"):
        with (folder / f"{source}_exports.csv").open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDS:
                raise ValueError(f"Unexpected columns in {f.name}")
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError(f"Malformed row in {f.name} line {reader.line_num}")
                amount = row["total"].strip()
                if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", amount):
                    raise ValueError(f"Invalid total for {row['order_id']}")
                payment = Payment(source=source, order_id=row["order_id"],
                                  day=date.fromisoformat(row["day"]), cents=int(Decimal(amount)*100))
                payments.append(payment)
                venue = match(row["restaurant"], row["address"])
                key = normalize(row["item"])
                item, score, _ = process.extractOne(ALIASES.get(key, key), MENU.keys(),
                                                    processor=normalize, scorer=fuzz.ratio)
                if not venue.venue or score < 85:
                    held.append(dict(row, source=source, confidence="low",
                                     venue_score=venue.score, item_score=score, review=venue.review))
                    continue
                sales.append(Sale(**payment.model_dump(), venue=venue.venue, item=item,
                                  category=MENU[item], confidence="high"))
    with output.open("w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS + ["source", "confidence", "venue_score",
                                             "item_score", "review"])
        writer.writeheader()
        writer.writerows(held)
    return payments, sales
