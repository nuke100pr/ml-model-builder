"""One supervisor per installation. Child lifetime is bounded per job."""

import io
import json
import os
import resource
import subprocess
import sys
import time
from uuid import UUID

from server.store import QUERY, checked, db, one, path, sha


def fail(key, message):
    one(
        """UPDATE jobs SET status='FAILED',error=%s,finished=now()
 WHERE id=%s AND status IN ('PREPARING','TRAINING','EVALUATING') RETURNING id""",
        (message, key),
    )


def run(key):
    resource.setrlimit(resource.RLIMIT_CPU, (100, 105))
    resource.setrlimit(resource.RLIMIT_AS, (3 * 1024**3, 3 * 1024**3))
    import joblib

    from ml.data import parse
    from ml.pipeline import Invalid, fit

    row = one(QUERY + " WHERE j.id=%s", (key,))
    if not row:
        return

    def stage(status):
        if not one(
            "UPDATE jobs SET status=%s WHERE id=%s AND status NOT IN ('CANCELLED','FAILED') RETURNING id",
            (status, key),
        ):
            raise SystemExit

    try:
        frame = parse(checked(row["dataset"], row["sha"]))
        artifact, metrics, env = fit(frame, row["config"], row["algorithm"], stage)
        buf = io.BytesIO()
        joblib.dump(artifact, buf, compress=3)
        data = buf.getvalue()
        if len(data) > 25_000_000:
            raise Invalid("Model exceeds 25 MB. Reduce tree count or depth.")
        with db() as con:
            if not con.execute(
                "UPDATE jobs SET status='COMPLETED',finished=now() WHERE id=%s AND status='EVALUATING' RETURNING id",
                (key,),
            ).fetchone():
                return
            path(key).write_bytes(data)
            con.execute(
                "INSERT INTO models(id,metrics,artifact_sha,bytes,environment) VALUES(%s,%s,%s,%s,%s)",
                (
                    key,
                    json.dumps(metrics, allow_nan=False),
                    sha(data),
                    len(data),
                    json.dumps(env),
                ),
            )
    except Invalid as exc:
        fail(key, str(exc))
    except Exception as exc:
        print("Failed", key, type(exc).__name__, flush=True)
        fail(
            key,
            "Training failed. Check feature types, class counts and resource limits.",
        )


def supervise():
    with db() as con:
        con.execute(
            "UPDATE jobs SET status='FAILED',finished=now(),error='Worker restarted' WHERE status IN ('PREPARING','TRAINING','EVALUATING')"
        )
    while True:
        job = one("""UPDATE jobs SET status='PREPARING',started=now() WHERE id=(
  SELECT id FROM jobs WHERE status='QUEUED' ORDER BY created,id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id""")
        if not job:
            time.sleep(0.6)
            continue
        key = job["id"]
        with subprocess.Popen(
            [sys.executable, "-m", "server.worker", str(key)],
            env={
                **os.environ,
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "MKL_NUM_THREADS": "1",
            },
        ) as child:
            deadline = time.monotonic() + 120
            while child.poll() is None:
                state = one("SELECT status FROM jobs WHERE id=%s", (key,))
                if (
                    not state
                    or state["status"] == "CANCELLED"
                    or time.monotonic() > deadline
                ):
                    child.kill()
                    break
                time.sleep(0.45)
        fail(key, "Worker stopped or reached the time limit.")
        if not one("SELECT id FROM models WHERE id=%s", (key,)):
            path(key).unlink(missing_ok=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        run(UUID(sys.argv[1]))
    else:
        supervise()
