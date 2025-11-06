BEGIN;
CREATE TABLE users (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), email text UNIQUE NOT NULL, password_hash text NOT NULL,
 created timestamptz DEFAULT now()
);
CREATE TABLE sessions (
 digest text PRIMARY KEY, owner uuid NOT NULL REFERENCES users ON DELETE CASCADE,
 expires timestamptz NOT NULL DEFAULT now()+interval '7 days'
);
CREATE INDEX ON sessions(expires);
CREATE TABLE workspaces (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), owner uuid UNIQUE NOT NULL REFERENCES users ON DELETE CASCADE,
 name text NOT NULL DEFAULT 'Personal workspace'
);
CREATE TABLE datasets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), workspace uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 name text NOT NULL, version int NOT NULL CHECK(version>0), sha text NOT NULL,
 profile jsonb NOT NULL, created timestamptz DEFAULT now(), UNIQUE(workspace,name,version), UNIQUE(workspace,id)
);
CREATE TABLE experiments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), workspace uuid NOT NULL, dataset uuid NOT NULL,
 config jsonb NOT NULL, created timestamptz DEFAULT now(),
 FOREIGN KEY(workspace,dataset) REFERENCES datasets(workspace,id) ON DELETE CASCADE
);
CREATE INDEX ON experiments(workspace,created);
CREATE TABLE jobs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), experiment uuid NOT NULL REFERENCES experiments ON DELETE CASCADE,
 algorithm text NOT NULL, status text NOT NULL DEFAULT 'QUEUED' CHECK(status IN
 ('QUEUED','PREPARING','TRAINING','EVALUATING','COMPLETED','CANCELLED','FAILED')),
 created timestamptz DEFAULT now(), started timestamptz, finished timestamptz, error text,
 UNIQUE(experiment,algorithm)
);
CREATE INDEX ON jobs(status,created);
CREATE TABLE models (
 id uuid PRIMARY KEY REFERENCES jobs ON DELETE CASCADE, version bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 metrics jsonb NOT NULL, artifact_sha text NOT NULL, bytes bigint NOT NULL, environment jsonb NOT NULL,
 created timestamptz DEFAULT now()
);
CREATE TABLE deployments (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), model uuid UNIQUE NOT NULL REFERENCES models ON DELETE CASCADE,
 digest text UNIQUE NOT NULL, created timestamptz DEFAULT now()
);
CREATE TABLE predictions (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, model uuid NOT NULL REFERENCES models ON DELETE CASCADE,
 batch int NOT NULL, elapsed_ms float NOT NULL, created timestamptz DEFAULT now()
);
CREATE INDEX ON predictions(model,created);
-- Contracts reserved for the separate advanced training worker.
CREATE TABLE tuning_sets (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),workspace uuid NOT NULL REFERENCES workspaces ON DELETE CASCADE,
 object_key text UNIQUE NOT NULL, sha text NOT NULL
);
CREATE TABLE tuning_jobs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), dataset uuid NOT NULL REFERENCES tuning_sets ON DELETE CASCADE,
 base_revision text NOT NULL, config jsonb NOT NULL, state text NOT NULL, created timestamptz DEFAULT now()
);
CREATE TABLE adapters (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), job uuid NOT NULL REFERENCES tuning_jobs ON DELETE CASCADE,
 object_key text UNIQUE NOT NULL, sha text NOT NULL
);
CREATE TABLE benchmarks (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), model uuid REFERENCES models ON DELETE CASCADE,
 adapter uuid REFERENCES adapters ON DELETE CASCADE, settings jsonb NOT NULL, results jsonb NOT NULL,
 CHECK(num_nonnulls(model,adapter)=1)
);
COMMIT;
