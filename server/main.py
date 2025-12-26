import csv
import io
import json
import os
import secrets
import time
from collections import defaultdict, deque
from typing import Annotated, Literal
from uuid import UUID

import joblib
from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, Field

from ml.data import parse, profile
from ml.pipeline import OPTIONS, Invalid, predict
from server.store import QUERY, checked, db, many, one, path, sha

app = FastAPI(title="Modelbench", version="1.0")
passwords = PasswordHash.recommended()
rates = defaultdict(deque)
EXAMPLES = ["housing", "churn", "sales", "transactions", "loans", "support"]


@app.middleware("http")
async def protect(req: Request, call_next):
    if req.method not in ("GET", "HEAD"):
        if req.headers.get("x-builder") != "1" and not req.headers.get(
            "authorization", ""
        ).startswith("Bearer "):
            return JSONResponse({"detail": "Supply X-Builder: 1"}, 403)
        if (
            req.headers.get("transfer-encoding")
            or int(req.headers.get("content-length", 0)) > 5_100_000
        ):
            return JSONResponse(
                {"detail": "Use a fixed length upload up to 5 MB."}, 413
            )
        auth = req.url.path.startswith("/auth")
        hits = rates[req.client.host, auth]
        while hits and hits[0] < time.monotonic() - 60:
            hits.popleft()
        if len(hits) >= (15 if auth else 100):
            return JSONResponse({"detail": "Rate limit reached. Wait one minute."}, 429)
        hits.append(time.monotonic())
    res = await call_next(req)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "frame-ancestors 'none'"
            if req.url.path in ["/docs", "/redoc"]
            else "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        }
    )
    return res


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse(
        {
            "detail": "Invalid input. Check "
            + ", ".join(str(e["loc"][-1]) for e in exc.errors())
        },
        422,
    )


def require(row):
    if not row:
        raise HTTPException(404, "Record not found.")
    return row


def digest(token):
    return sha(token.encode())


def current(req: Request):
    if req.headers.get("authorization"):
        raise HTTPException(403, "Use a session.")
    user = one(
        "SELECT w.id,u.email FROM sessions s JOIN users u ON u.id=s.owner JOIN workspaces w ON w.owner=u.id WHERE digest=%s AND expires>now()",
        (digest(req.cookies.get("sid", "")),),
    )
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


User = Annotated[dict, Depends(current)]


class Login(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10, max_length=150)


@app.post("/auth/register")
@app.post("/auth/login")
def login(body: Login, req: Request, response: Response):
    email = body.email.lower()
    with db() as con:
        if req.url.path.endswith("register"):
            row = con.execute(
                "INSERT INTO users(email,password_hash) VALUES(%s,%s) ON CONFLICT DO NOTHING RETURNING id",
                (email, passwords.hash(body.password)),
            ).fetchone()
            if not row:
                raise HTTPException(409, "Email already registered.")
            con.execute("INSERT INTO workspaces(owner) VALUES(%s)", (row["id"],))
        else:
            row = con.execute(
                "SELECT id,password_hash FROM users WHERE email=%s", (email,)
            ).fetchone()
            if not row or not passwords.verify(body.password, row["password_hash"]):
                raise HTTPException(401, "Invalid credentials.")
        token = secrets.token_urlsafe(32)
        con.execute("DELETE FROM sessions WHERE expires<=now()")
        con.execute(
            "INSERT INTO sessions(digest,owner) VALUES(%s,%s)",
            (digest(token), row["id"]),
        )
        response.set_cookie(
            "sid",
            token,
            httponly=True,
            samesite="lax",
            secure=os.getenv("SECURE_COOKIES") == "true",
            max_age=604800,
        )
    return {"email": email}


@app.get("/auth/me")
def me(user: User):
    return {**user, "options": OPTIONS, "examples": EXAMPLES}


@app.post("/auth/logout")
def logout(req: Request, response: Response, user: User):
    one(
        "DELETE FROM sessions WHERE digest=%s RETURNING owner",
        (digest(req.cookies["sid"]),),
    )
    response.delete_cookie("sid")
    return {}


@app.get("/examples/{key}")
def sample(key: str):
    if key not in EXAMPLES:
        raise HTTPException(404)
    return FileResponse(
        "examples/" + key + ".csv", media_type="text/csv", filename=key + ".csv"
    )


@app.post("/datasets/upload", status_code=201)
def upload(user: User, file: UploadFile):
    name = (file.filename or "").strip()
    if not name.lower().endswith(".csv") or len(name) > 150:
        raise HTTPException(415, "Choose a CSV file.")
    raw = file.file.read(5_000_001)
    try:
        stats = json.dumps(profile(parse(raw)), allow_nan=False)
    except (ValueError, OverflowError, csv.Error, TypeError) as exc:
        raise HTTPException(
            422,
            str(exc)
            if type(exc) is ValueError
            and str(exc).startswith(("Use ", "Provide ", "Expected ", "Remove "))
            else "Invalid CSV. Check encoding, row width and numeric ranges.",
        ) from exc
    with db() as con:
        w = user["id"]
        con.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (w,))
        if (
            con.execute(
                "SELECT count(*) n FROM datasets WHERE workspace=%s", (w,)
            ).fetchone()["n"]
            >= 25
        ):
            raise HTTPException(
                429, "Delete an old dataset first. Limit of 25 versions."
            )
        row = con.execute(
            """INSERT INTO datasets(workspace,name,version,sha,profile)
  SELECT %s,%s,coalesce(max(version),0)+1,%s,%s FROM datasets WHERE workspace=%s AND name=%s RETURNING id,version""",
            (w, name, sha(raw), stats, w, name),
        ).fetchone()
        path(row["id"]).write_bytes(raw)
        return row


@app.get("/datasets")
def datasets(user: User):
    return many(
        """SELECT id,name,version,created,profile->'rows' AS rows FROM datasets WHERE workspace=%s ORDER BY created DESC""",
        (user["id"],),
    )


@app.get("/datasets/{key}")
@app.get("/datasets/{key}/statistics")
def dataset(key: UUID, user: User):
    return require(
        one("SELECT * FROM datasets WHERE workspace=%s AND id=%s", (user["id"], key))
    )


@app.delete("/datasets/{key}")
def remove(key: UUID, user: User):
    with db() as con:
        require(
            con.execute(
                "SELECT id FROM datasets WHERE id=%s AND workspace=%s FOR UPDATE",
                (key, user["id"]),
            ).fetchone()
        )
        keys = con.execute(
            "SELECT j.id FROM jobs j JOIN experiments e ON e.id=j.experiment WHERE e.dataset=%s FOR UPDATE",
            (key,),
        ).fetchall()
        con.execute("DELETE FROM datasets WHERE id=%s", (key,))
    for k in [key] + [r["id"] for r in keys]:
        path(k).unlink(missing_ok=True)
    return {}


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: UUID
    task: Literal["classification", "regression", "anomaly"]
    target: str | None = None
    features: list[str] = Field(min_length=1, max_length=40)
    algorithms: list[str] = Field(min_length=1, max_length=8)
    holdout: float = Field(0.2, ge=0.15, le=0.4)
    seed: int = Field(42, ge=0, le=1000000)
    time: str | None = None
    trees: int = Field(60, ge=10, le=200)
    depth: int = Field(5, ge=1, le=12)
    contamination: float = Field(0.05, ge=0.001, le=0.5)
    cv: bool = False


@app.post("/experiments", status_code=202)
@app.post("/training/jobs", status_code=202)
def start(c: Config, user: User):
    w = user["id"]
    with db() as con:
        con.execute("SELECT id FROM workspaces WHERE id=%s FOR UPDATE", (w,))
        info = require(
            con.execute(
                "SELECT profile FROM datasets WHERE id=%s AND workspace=%s FOR SHARE",
                (c.dataset, w),
            ).fetchone()
        )["profile"]
        cols = info["columns"]
        if (
            not set(c.features) <= set(cols)
            or len(set(c.features)) != len(c.features)
            or c.target in c.features
            or c.time in c.features
        ):
            raise HTTPException(422, "Exclude target and time columns from features.")
        if (c.task != "anomaly" or c.target is not None) and c.target not in cols:
            raise HTTPException(422, "Choose a target.")
        if c.time and (c.time not in cols or c.time == c.target):
            raise HTTPException(422, "Choose a separate time column.")
        if c.cv and (c.time or c.task == "anomaly"):
            raise HTTPException(
                422, "Three-fold CV requires a random supervised split."
            )
        if c.task == "regression" and cols[c.target]["kind"] != "number":
            raise HTTPException(422, "Regression needs a numeric target.")
        if not set(c.algorithms) <= set(OPTIONS[c.task]) or len(
            set(c.algorithms)
        ) != len(c.algorithms):
            raise HTTPException(422, "Unsupported or duplicate algorithm.")
        count = con.execute(
            "SELECT count(*) n FROM jobs j JOIN experiments e ON e.id=j.experiment WHERE e.workspace=%s AND j.created>now()-interval '24 hours'",
            (w,),
        ).fetchone()["n"]
        if count + len(c.algorithms) > 60:
            raise HTTPException(429, "Daily limit of 60 training jobs reached.")
        exp = con.execute(
            "INSERT INTO experiments(workspace,dataset,config) VALUES(%s,%s,%s) RETURNING id",
            (w, c.dataset, c.model_dump_json()),
        ).fetchone()
        jobs = [
            con.execute(
                "INSERT INTO jobs(experiment,algorithm) VALUES(%s,%s) RETURNING id",
                (exp["id"], a),
            ).fetchone()["id"]
            for a in c.algorithms
        ]
        return {**exp, "jobs": jobs}


@app.get("/experiments")
def experiments(user: User):
    return many(
        "SELECT * FROM experiments WHERE workspace=%s ORDER BY created DESC",
        (user["id"],),
    )


@app.get("/experiments/compare")
def compare(experiment: UUID, user: User):
    return many(
        QUERY
        + " WHERE e.workspace=%s AND e.id=%s AND m.id IS NOT NULL ORDER BY m.version",
        (user["id"], experiment),
    )


@app.get("/experiments/{key}")
def experiment(key: UUID, user: User):
    return require(
        one("SELECT * FROM experiments WHERE workspace=%s AND id=%s", (user["id"], key))
    )


@app.get("/training/jobs")
def jobs(user: User):
    return many(
        """SELECT j.*,e.dataset,d.name,d.version AS dataset_version,e.config->>'task' AS task,m.version FROM jobs j JOIN experiments e ON j.experiment=e.id JOIN datasets d ON d.id=e.dataset LEFT JOIN models m ON m.id=j.id WHERE e.workspace=%s ORDER BY j.created DESC,j.algorithm""",
        (user["id"],),
    )


@app.get("/training/jobs/{key}")
def job(key: UUID, user: User):
    return require(one(QUERY + " WHERE e.workspace=%s AND j.id=%s", (user["id"], key)))


@app.post("/training/jobs/{key}/cancel")
def cancel(key: UUID, user: User):
    return require(
        one(
            """UPDATE jobs j SET status='CANCELLED',finished=now() FROM experiments e WHERE e.id=j.experiment AND e.workspace=%s AND j.id=%s AND j.status IN ('QUEUED','PREPARING','TRAINING','EVALUATING') RETURNING j.status""",
            (user["id"], key),
        )
    )


@app.get("/models")
def models(user: User):
    return many(
        QUERY + " WHERE e.workspace=%s AND m.id IS NOT NULL ORDER BY m.version DESC",
        (user["id"],),
    )


@app.get("/models/{key}")
def model(key: UUID, user: User):
    return require(one(QUERY + " WHERE e.workspace=%s AND m.id=%s", (user["id"], key)))


@app.get("/models/{key}/versions")
def versions(key: UUID, user: User):
    row = model(key, user)
    return many(
        QUERY
        + " WHERE e.workspace=%s AND d.name=%s AND j.algorithm=%s AND m.id IS NOT NULL ORDER BY m.version DESC",
        (user["id"], row["name"], row["algorithm"]),
    )


@app.delete("/models/{key}")
def retire(key: UUID, user: User):
    model(key, user)
    one("DELETE FROM models WHERE id=%s RETURNING id", (key,))
    path(key).unlink(missing_ok=True)
    return {}


@app.post("/models/{key}/deploy")
def deploy(key: UUID, user: User):
    model(key, user)
    token = secrets.token_urlsafe(32)
    row = one(
        "INSERT INTO deployments(model,digest) VALUES(%s,%s) ON CONFLICT(model) DO UPDATE SET digest=excluded.digest,created=now() RETURNING id",
        (key, digest(token)),
    )
    return {**row, "token": token, "path": f"/models/{key}/predict"}


@app.get("/deployments")
def deployments(user: User):
    return many(
        "SELECT p.id,p.created,p.model FROM deployments p JOIN jobs j ON p.model=j.id JOIN experiments e ON j.experiment=e.id WHERE e.workspace=%s",
        (user["id"],),
    )


@app.get("/deployments/{key}")
def deployment(key: UUID, user: User):
    return require(next((d for d in deployments(user) if d["id"] == key), None))


@app.delete("/deployments/{key}")
def revoke(key: UUID, user: User):
    deployment(key, user)
    one("DELETE FROM deployments WHERE id=%s RETURNING id", (key,))
    return {}


class Batch(BaseModel):
    rows: list[dict[str, str | float | int | None]] = Field(
        min_length=1, max_length=250
    )


@app.post("/models/{key}/predict")
def infer(key: UUID, body: Batch, req: Request):
    auth = req.headers.get("authorization", "")
    if auth:
        if not auth.startswith("Bearer "):
            raise HTTPException(401)
        row = require(
            one(QUERY + " WHERE p.model=%s AND p.digest=%s", (key, digest(auth[7:])))
        )
    else:
        row = model(key, current(req))
    if (
        one(
            "SELECT count(*) n FROM predictions WHERE model=%s AND created>now()-interval '1 minute'",
            (key,),
        )["n"]
        >= 60
    ):
        raise HTTPException(429, "Prediction limit reached.")
    start = time.perf_counter()
    try:
        bundle = joblib.load(io.BytesIO(checked(key, row["artifact_sha"])))
        result = predict(bundle, body.rows)
    except Invalid as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(409, "Model unavailable or incompatible.") from exc
    elapsed = (time.perf_counter() - start) * 1000
    one(
        "INSERT INTO predictions(model,batch,elapsed_ms) VALUES(%s,%s,%s) RETURNING id",
        (key, len(result), elapsed),
    )
    return {
        "model": key,
        "version": row["version"],
        "predictions": result,
        "elapsed_ms": elapsed,
    }


app.mount("/", StaticFiles(directory="web", html=True), name="web")
