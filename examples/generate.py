"""Synthetic examples. No external data or real customer records."""

from pathlib import Path

import numpy as np
import pandas as pd

rng = np.random.default_rng(21)
n = 360


def save(name, **fields):
    pd.DataFrame(fields).to_csv(Path(__file__).parent / (name + ".csv"), index=False)


years = rng.integers(1, 80, n)
area = rng.integers(450, 3500, n)
region = rng.choice(["North", "Central", "South"], n)
save(
    "housing",
    area=area,
    age=years,
    region=region,
    price=np.round(
        200 * area
        - 700 * years
        + 35000 * (region == "Central")
        + rng.normal(0, 25000, n)
    ),
)
tickets = rng.poisson(2, n)
fee = rng.integers(20, 120, n)
save(
    "churn",
    months=years,
    plan=region,
    monthly_fee=fee,
    tickets=tickets,
    churn=np.where(
        tickets * 2 + fee * 0.03 - years * 0.08 + rng.normal(0, 2, n) > 5, "yes", "no"
    ),
)
amount = rng.lognormal(4, 1, n).round(2)
hour = rng.integers(0, 24, n)
foreign = rng.integers(0, 2, n)
save(
    "transactions",
    amount=amount,
    hour=hour,
    international=foreign,
    flag=((amount > 220) | ((hour < 4) & (foreign == 1) & (amount > 80))).astype(int),
)
save(
    "sales",
    day=pd.date_range("2025-01-01", periods=n),
    visits=area,
    region=region,
    sales=(area * 0.4 + rng.normal(0, 100, n)).round(2),
)
save(
    "loans",
    term=years,
    monthly_income=area * 3,
    payment=fee * 10,
    review=(fee * 10 > area * 1.1).astype(int),
)
words = rng.choice(["return", "exchange", "delay", "shipment"], n)
save(
    "support",
    keyword=words,
    length=rng.integers(20, 500, n),
    priority=region,
    topic=np.where(np.isin(words, ["return", "exchange"]), "returns", "shipping"),
)
