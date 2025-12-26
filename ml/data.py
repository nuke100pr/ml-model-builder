import csv
import io
import json

import numpy as np
import pandas as pd


def parse(raw: bytes) -> pd.DataFrame:
    if not 0 < len(raw) <= 5_000_000 or b"\x00" in raw:
        raise ValueError("Expected a UTF-8 CSV up to 5 MB.")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    headers = next(reader, [])
    if (
        not 2 <= len(headers) <= 50
        or len(set(headers)) != len(headers)
        or any(not h.strip() or len(h) > 80 or h.strip() != h for h in headers)
    ):
        raise ValueError("Use 2–50 distinct headers without surrounding spaces.")
    for i, row in enumerate(reader):
        if i >= 20000 or len(row) != len(headers) or any(len(s) > 1000 for s in row):
            raise ValueError(
                "Use at most 20,000 rows, consistent widths and cells under 1,001 characters."
            )
    df = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig", true_values=None)
    if len(df) < 20:
        raise ValueError("Provide at least 20 rows.")
    if not np.isfinite(
        df.select_dtypes("number").fillna(0).to_numpy(dtype=float)
    ).all():
        raise ValueError("Remove infinite numeric values.")
    for col in df.select_dtypes(exclude="number"):
        df[col] = (
            df[col].map(lambda v: str(v) if pd.notna(v) else np.nan).astype(object)
        )
    return df


def profile(df: pd.DataFrame) -> dict:
    cols = {}
    nums = df.select_dtypes("number")
    for col, s in df.items():
        v = s.dropna()
        d = {
            "kind": "number" if col in nums else "category",
            "dtype": str(s.dtype),
            "missing": int(s.isna().sum()),
            "unique": int(v.nunique()),
        }
        if col in nums and len(v):
            lo, hi = v.quantile([0.25, 0.75])
            margin = 1.5 * (hi - lo)
            values, edges = np.histogram(v.to_numpy(float), bins=10)
            d.update(
                mean=float(v.mean()),
                median=float(v.median()),
                minimum=float(v.min()),
                maximum=float(v.max()),
                outliers=int(((v < lo - margin) | (v > hi + margin)).sum()),
            )
            d["bins"] = [
                [f"{edges[i]:.3g} – {edges[i + 1]:.3g}", int(n)]
                for i, n in enumerate(values)
            ]
        else:
            d["bins"] = [[str(k), int(n)] for k, n in v.value_counts().head(12).items()]
        cols[col] = d
    return dict(
        headers=list(df.columns),
        rows=len(df),
        columns=cols,
        memory=int(df.memory_usage(deep=True).sum()),
        duplicates=int(df.duplicated().sum()),
        preview=json.loads(df.head(10).to_json(orient="records")),
        correlation=json.loads(nums.corr().round(3).to_json()),
    )
