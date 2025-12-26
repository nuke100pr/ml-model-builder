import os
import time
from pathlib import Path
from uuid import uuid4

import httpx

from server.store import db


def test_lifecycle():
    url = os.getenv("TEST_URL", "http://127.0.0.1:8080")
    a, b = [
        httpx.Client(base_url=url, headers={"X-Builder": "1"}, timeout=20)
        for _ in range(2)
    ]
    emails = []
    key = None
    try:
        for user in [a, b]:
            emails.append(str(uuid4()) + "@example.org")
            user.post(
                "/auth/register",
                json={"email": emails[-1], "password": "private-test-user"},
            ).raise_for_status()
        data = Path("examples/churn.csv").read_bytes()
        key = (
            a.post("/datasets/upload", files={"file": ("churn.csv", data)})
            .raise_for_status()
            .json()["id"]
        )
        assert b.get("/datasets/" + key).status_code == 404
        assert a.get("/datasets/" + key).json()["profile"]["headers"][-1] == "churn"
        config = dict(
            dataset=key,
            task="classification",
            target="churn",
            features=["months", "plan", "monthly_fee", "tickets"],
            algorithms=["Logistic regression", "LightGBM", "XGBoost"],
        )
        assert (
            a.post("/experiments", json={**config, "features": ["churn"]}).status_code
            == 422
        )
        exp = a.post("/experiments", json=config).raise_for_status().json()
        for _ in range(120):
            jobs = a.get("/training/jobs").json()
            if all(j["finished"] for j in jobs):
                break
            time.sleep(1)
        assert all(j["status"] == "COMPLETED" for j in jobs), jobs
        results = a.get("/experiments/compare", params={"experiment": exp["id"]}).json()
        assert (
            len(results) == 3
            and len({j["metrics"]["split_hash"] for j in results}) == 1
        )
        prefix = "/models/" + results[0]["id"]
        assert b.get(prefix).status_code == 404
        assert b.post(prefix + "/deploy").status_code == 404
        token = a.post(prefix + "/deploy").raise_for_status().json()
        headers = {"Authorization": "Bearer " + token["token"]}
        inputs = {
            "rows": [{"months": 15, "plan": "unknown", "monthly_fee": 45, "tickets": 2}]
            * 2
        }
        assert b.post(token["path"], json=inputs).status_code == 404
        assert a.post(token["path"], json={"rows": [{}]}).status_code == 422
        assert (
            len(
                httpx.post(url + token["path"], headers=headers, json=inputs)
                .raise_for_status()
                .json()["predictions"]
            )
            == 2
        )
        a.delete("/deployments/" + token["id"]).raise_for_status()
        assert (
            httpx.post(url + token["path"], headers=headers, json=inputs).status_code
            == 404
        )
        second = a.post(
            "/experiments", json={**config, "algorithms": ["Random forest"]}
        ).json()["jobs"][0]
        assert (
            a.post("/training/jobs/" + second + "/cancel").json()["status"]
            == "CANCELLED"
        )
    finally:
        if key:
            a.delete("/datasets/" + key)
        with db() as conn:
            conn.execute("DELETE FROM users WHERE email=ANY(%s)", (emails,))
