import hashlib
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()
ROOT = Path(os.getenv("OBJECT_DIR", "objects"))
ROOT.mkdir(mode=0o700, exist_ok=True)


def db():
    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        port=os.getenv("PGPORT", "55433"),
        user="builder",
        dbname="builder",
        password=os.environ["POSTGRES_PASSWORD"],
        row_factory=dict_row,
    )


def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()


def path(key):
    return ROOT / str(key)


def checked(key, digest):
    data = path(key).read_bytes()
    if sha(data) != digest:
        raise ValueError("Integrity check failed")
    return data


def one(sql, args=()):
    with db() as con:
        return con.execute(sql, args).fetchone()


def many(sql, args=()):
    with db() as con:
        return con.execute(sql, args).fetchall()


QUERY = """SELECT j.*,e.workspace,e.dataset,e.config,d.name,d.version AS dataset_version,d.sha,
 m.version,m.metrics,m.bytes,m.environment,m.artifact_sha,p.id AS deployment
 FROM jobs j JOIN experiments e ON j.experiment=e.id JOIN datasets d ON d.id=e.dataset
 LEFT JOIN models m ON m.id=j.id LEFT JOIN deployments p ON p.model=m.id """
