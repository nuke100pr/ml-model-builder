from pathlib import Path

import pytest

from ml.data import parse
from ml.pipeline import OPTIONS, fit, predict


@pytest.mark.parametrize("task,algo", [(t, a) for t in OPTIONS for a in OPTIONS[t]])
def test_algorithm(task, algo):
    name = {
        "classification": "churn",
        "regression": "housing",
        "anomaly": "transactions",
    }[task]
    df = parse(Path("examples/" + name + ".csv").read_bytes())
    df.loc[0, df.columns[0]] = float("nan")
    c = dict(
        features=list(df.columns[:-1]),
        target=df.columns[-1],
        seed=4,
        task=task,
        trees=10,
        depth=3,
        holdout=0.2,
        cv=False,
        time=None,
        contamination=0.05,
    )
    bundle, m, env = fit(df, c, algo, lambda s: None)
    assert m["scores"] and m["train_rows"] + m["validation_rows"] == len(
        df.drop_duplicates()
    )
    assert len(predict(bundle, [df.iloc[2, :-1].to_dict()])) == 1


def test_chronological_holdout_does_not_influence_scaling():
    import pandas as pd

    df = pd.DataFrame(
        {
            "day": range(50),
            "x": [1, 2] * 20 + [100000] * 10,
            "category": ["seen"] * 40 + ["new"] * 10,
            "y": range(50),
        }
    )
    c = dict(
        features=["x", "category"],
        target="y",
        seed=0,
        task="regression",
        trees=20,
        depth=5,
        holdout=0.2,
        cv=False,
        time="day",
    )
    b, metrics, _ = fit(df, c, "Linear regression", lambda _: None)
    assert metrics["train_rows"] == 40
    assert b["pipe"][0].named_transformers_["number"][-1].mean_[0] == 1.5
    assert "new" not in b["pipe"][0].named_transformers_["category"][-1].categories_[0]


def test_unlabelled_anomaly_has_no_accuracy():
    df = parse(Path("examples/transactions.csv").read_bytes())
    c = dict(
        features=["amount", "hour", "international"],
        target=None,
        seed=2,
        task="anomaly",
        trees=15,
        depth=5,
        holdout=0.2,
        cv=False,
        time=None,
        contamination=0.05,
    )
    _, metrics, _ = fit(df, c, "Isolation forest", lambda _: None)
    assert "accuracy" not in metrics["scores"]
    assert metrics["review"]


def test_reject_csv_with_duplicate_names():
    with pytest.raises(ValueError):
        parse(b"x,x\n1,2\n")
