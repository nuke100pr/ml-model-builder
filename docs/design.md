# Model Builder · requirements and architecture

## Users and acceptance criteria

Students and analysts need to understand their dataset before training. Developers need a stable input contract for prediction. Operators need resource limits and private, reproducible model versions. The personal workspace is the access boundary.

| Requirement | Acceptance check |
| --- | --- |
| R1 Accounts | Register, sign in and revoke a session. A second account cannot retrieve a known dataset, job or model ID. |
| R2 Dataset | Upload bounded UTF-8 CSV, inspect typed preview, missing values, duplicates, memory, summary, distributions, correlations and outliers. Same-name uploads get separate versions. |
| R3 Training | Select target, features, problem, estimators, split, seed and parameters. Reject incompatible choices before fitting. Train outside HTTP handlers. |
| R4 Evaluation | Compare only candidates sharing a partition. Inspect class metrics or regression errors, timings, importance and assumptions. Never market exploratory validation as final test performance. |
| R5 Inference | Enter a record or batch. Validate schema, apply saved transformations, and return versioned predictions. Never load client models. |
| R6 Operations | Inspect runs, cancel work, activate or revoke scoped API credentials, delete source data and derived versions. Flagged transactions require human review. |
| R7 Advanced | Separate GPU jobs for supported deep networks and parameter-efficient transformer training. Compare compatible inference formats using measured quality and resource use. |
| R8 Launch | Require TLS, storage isolation, retention controls, cost monitoring, abuse handling, recovery tests and production observability before public signup. |

## Architecture and technology decisions

```mermaid
flowchart LR
 UI[Browser dashboard] --> API[FastAPI]
 Client[Bearer client] --> Serve[Prediction handler]
 API --> DB[(PostgreSQL)]
 API --> Store[Private object directory]
 DB --> Worker[CPU queue supervisor]
 Worker --> Fit[Bounded Python child]
 Fit --> Store
 Fit --> DB
 Serve --> DB
 Serve --> Store
 DB -.-> GPU[Future restricted GPU queue]
```

1. FastAPI and Pydantic define the HTTP boundary. A same-origin browser interface removes a second runtime from local setup. PostgreSQL handles transactional state, job claims and ownership. Small version metadata fits JSONB. CSV and pipeline bytes live outside the web root behind UUID keys. Replace the local object directory with encrypted private bucket storage before horizontal scaling.
2. pandas infers tabular types and NumPy computes distributions and numeric diagnostics. A scikit-learn Pipeline binds feature transforms to each fitted estimator. XGBoost and LightGBM provide separate CPU boosting implementations. Use one FastAPI serving path until measured load justifies an independent inference tier.
3. One experiment freezes common settings. One child per candidate limits memory lifetime, allows cancellation and measures peak resident memory. Job status is durable. Training never executes uploaded scripts. Only integrity-checked, worker-created artifacts can enter the loader. The metadata database and worker are trusted infrastructure.
4. Keep PyTorch, transformer weights and GPU drivers out of the classical environment. Advanced deployment contracts must identify model licence, checkpoint digest, hardware, calibration data and precision.

## Database and code map

See [PostgreSQL DDL](../database/schema.sql). Each dataset row is an immutable version. A model shares its successful job ID and has a unique registry version. Cascading foreign keys remove dependent metadata. Deletion must also remove private files. Prediction logs omit feature values.

```mermaid
erDiagram
 users ||--o{ sessions : owns
 users ||--|| workspaces : owns
 workspaces ||--o{ datasets : versions
 datasets ||--o{ experiments : configures
 experiments ||--|{ jobs : schedules
 jobs ||--o| models : registers
 models ||--o| deployments : activates
 models ||--o{ predictions : meters
 workspaces ||--o{ tuning_sets : holds
 tuning_sets ||--o{ tuning_jobs : trains
 tuning_jobs ||--o{ adapters : produces
 models ||--o{ benchmarks : measures
 adapters ||--o{ benchmarks : measures
```

| Location | Component |
| --- | --- |
| server/ | Authentication, scoped queries, object access, prediction, queue supervision |
| ml/ | CSV validation, profile, split, training, evaluation and reusable input transforms |
| web/ | Upload, inspect, train, compare, predict, deploy |
| database/ and compose.yaml | Initial DDL and persistent PostgreSQL |
| examples/ and tests/ | Synthetic data, pipeline and API checks |
| docs/ | Decisions, operations, results and interview guide |

## Pipeline and MLOps

```mermaid
sequenceDiagram
 actor User
 participant API
 participant DB
 participant Worker
 participant Objects
 User->>API: CSV
 API->>Objects: Store immutable bytes
 API->>DB: Register profile and checksum
 User->>API: Experiment configuration
 API->>DB: Insert experiment and queued candidates
 Worker->>DB: Claim one job
 Worker->>Objects: Verify source
 Worker->>Worker: Split, fit pipeline, evaluate
 Worker->>Objects: Save fitted pipeline
 Worker->>DB: Publish metrics, digest and version
 User->>API: Select version and predict
 API->>Objects: Verify artifact before loading
 API-->>User: Result and model identity
```

Keep labels outside the feature matrix. Remove exact duplicates before splitting. For classification stratify where possible. For temporal data sort by the selected timestamp and hold out the future. Use training-only imputation, scaling and one-hot encoding. Persist the entire pipeline. Compare candidates on the same held-out rows. Validation supports selection. Reserve separate untouched data for any final generalisation claim. Revoke a deployment before replacing it and activate an earlier version for rollback.

## Ordered roadmap

1. **Classical MVP.** Provision database and accounts, implement upload and EDA, then splitting, sklearn baselines, boosting, evaluation, comparison and browser prediction. Exit with R1–R5 on classification and regression.
2. **MLOps.** Add durable queue, experiment history, immutable dataset and model versions, resource metrics, cancellation, private deployment and anomaly review. Exercise R6 with a synthetic transaction dataset and a revoked token.
3. **Advanced module.** Build a PyTorch MLP with checkpoints and CPU tests. Validate ONNX output parity. Add a small licensed transformer with held-out text examples, SFT and PEFT LoRA. Gate QLoRA on compatible hardware. Benchmark full precision and quantized output quality before choosing precision. Test Triton for batching, vLLM for generation and TensorRT on supported GPUs. Restrict TorchServe to isolated educational comparison after maintenance review. Publish hardware, p50/p95/p99 latency, throughput, memory and accuracy with actual runs. Exit with R7.
4. **Public release.** Move storage and workers to restricted identities. Add quotas, deletion audits, restore drills, monitoring, feedback, onboarding and public demo workspaces. Run security and concurrent load tests against R8 before exposing the service.
