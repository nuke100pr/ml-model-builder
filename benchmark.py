"""Run candidates in separate CPU processes against a fixed synthetic split."""

import os, subprocess, sys, json, io, time, hashlib
from pathlib import Path


def run(name):
    import joblib
    import numpy as np
    from ml.data import parse
    from ml.pipeline import fit, predict

    raw = Path("examples/churn.csv").read_bytes()
    frame = parse(raw)
    config = dict(
        task="classification",
        features=list(frame.columns[:-1]),
        target="churn",
        time=None,
        seed=42,
        cv=False,
        holdout=0.2,
        depth=5,
        trees=60,
    )
    model, metrics, env = fit(frame, config, name, lambda _: None)
    blob = io.BytesIO()
    joblib.dump(model, blob, compress=3)
    samples = frame[config["features"]].head(32).to_dict(orient="records")

    def timing(rows):
        predict(model, rows)
        measurements = []
        for _ in range(100):
            start = time.perf_counter()
            predict(model, rows)
            measurements.append(1000 * (time.perf_counter() - start))
        return dict(
            mean_ms=np.mean(measurements),
            p50_ms=np.percentile(measurements, 50),
            p95_ms=np.percentile(measurements, 95),
            p99_ms=np.percentile(measurements, 99),
            rows_per_second=1000 * len(rows) / np.mean(measurements),
        )

    return dict(
        algorithm=name,
        configuration=config,
        sha256=hashlib.sha256(raw).hexdigest(),
        versions=env,
        artifact_bytes=len(blob.getvalue()),
        metrics=metrics,
        single=timing(samples[:1]),
        batch32=timing(samples),
    )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        print(json.dumps(run(sys.argv[1]), allow_nan=False))
    else:
        env = {
            **os.environ,
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
        }
        results = [
            json.loads(
                subprocess.check_output([sys.executable, __file__, name], env=env)
            )
            for name in ["Logistic regression", "Random forest", "LightGBM", "XGBoost"]
        ]
        assert len({r["metrics"]["split_hash"] for r in results}) == 1
        print(json.dumps(results, indent=2))
