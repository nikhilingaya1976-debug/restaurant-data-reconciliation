"""Reproducible paired exports. Each order has one line per source."""
import csv
from datetime import date, timedelta
from pathlib import Path

VENUES = [
    (("Joe's Pizza - Main St", "12 Main St."), ("Joes Pizza Main Street", "12 Main Street")),
    (("Joe's Pizza - West", "94 West Rd"), (" JOES Pizza West ", "94 WEST ROAD")),
    (("Harbor Grill", "7 Bay Ave"), ("Harbour Grill", "7 Bay Avenue")),
]
MENU = [
    ("Chicken Burger", "Chkn Burger", 1095),
    ("Fries", " fries ", 350),
    ("Coke 330ml", "Coca-Cola Can", 225),
    ("Brownie", "BROWNIE", 425),
    ("Delivery Fee", "Delivery charge", 299),
    ("Margherita", "Margheritta", 1399),
]


def generate(folder=Path("data")):
    folder.mkdir(parents=True, exist_ok=True)
    for app, source in enumerate(("pos", "delivery_app")):
        with (folder / f"{source}_exports.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["order_id", "day", "restaurant", "address", "item", "total"])
            for i in range(50):
                name, address = VENUES[i % 3][app]
                menu = MENU[(i + i // 6) % len(MENU)]
                item = menu[app]
                cents = menu[2] * (1 + i % 2)
                if app:
                    cents += {3: -125, 15: -200, 32: 50, 41: -75}.get(i, 0)
                    item = {6: "Special #9", 19: ""}.get(i, item)
                    if i == 27:
                        address = ""
                    if i == 46:
                        name = "Joes Pizza South"
                day = date(2026, 3, 2) + timedelta(days=i % 7)
                writer.writerow([f"ORD-{1000+i}", day, name, address, item, f"{cents/100:.2f}"])


if __name__ == "__main__":
    generate()
