# Modelbench · Machine Learning Model Builder

Train and compare tabular models in a browser. Upload a private CSV, inspect feature distributions, select a target and fit several candidates on the same split. Predict with the saved preprocessing pipeline or issue a revocable API key for a specific version.

![Modelbench dataset workspace](docs/dashboard.png)

## What works today

- Personal workspaces, Argon2 password hashing, revocable sessions and private dataset versions
- CSV preview, type inference, duplicate counts, missing values, histograms, numeric correlations and IQR outlier counts
- Classification and regression with linear models, trees, random forests, gradient boosting, KNN, XGBoost and LightGBM. SVM classification and Isolation Forest anomaly review
- Feature selection, random or chronological holdout, optional training-only cross-validation and configurable hyperparameters
- PostgreSQL job queue, cancellation, per-job processes, experiment history, versioned registry and integrity-checked artifacts
- Validation metrics, confusion matrices, class-specific scores, native and permutation importance
- Single and batch prediction, scoped API keys, deployment revocation and anomaly score CSV export

This release covers the classical ML and model management stages. It runs locally on CPU. GPU workflows, PyTorch, transformer fine-tuning, quantisation, ONNX and alternative serving backends belong to the separate advanced stage. The public release checklist remains open.

## Local setup

Use Linux x86-64 or WSL2, Python 3.12, Docker Compose v2 and an OpenMP runtime such as libgomp1. Run from the repository root. Keep the same local password and data directory between starts.

### 1. Install and initialise once

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -c "import pathlib,secrets; p=pathlib.Path('.env'); p.write_text(p.read_text().replace('POSTGRES_PASSWORD=', 'POSTGRES_PASSWORD='+secrets.token_hex(32)))"
docker compose up -d --wait
docker compose exec -T db psql -U builder -v ON_ERROR_STOP=1 < database/schema.sql
```

The Compose image supplies PostgreSQL 16 on loopback port 55433. The schema uses ordinary relational tables. CSV and pipeline bytes live under the private objects directory. Keep both stores together when backing up.

### 2. Start one worker

```sh
. .venv/bin/activate
python -m server.worker
```

Leave this terminal running. Without a worker, submitted training jobs stay queued.

### 3. Start the dashboard and prediction service in another terminal

```sh
. .venv/bin/activate
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m uvicorn server.main:app --port 8080
```

Open **http://127.0.0.1:8080**. API schemas are at /docs. On subsequent starts, run `docker compose up -d --wait` and repeat steps 2 and 3. Stop both processes with Ctrl+C and use `docker compose stop` to keep the database.

## First experiment

1. Register with a password of at least ten characters. Choose **House prices** to import a generated CSV.
2. Inspect price and area. Choose **Configure training**. Confirm regression, target price and the area, age and region inputs. Remove any leakage-prone columns when using your own files.
3. Select Linear regression and Random forest. Leave the seed at 42 and the validation fraction at 20%. Start training and wait for both candidates to finish.
4. Choose **Compare results**. Inspect MAE, RMSE and R². Open a model, change input values and predict. The initial form uses the first source row, so it is only an interface demonstration.
5. Choose **Deploy private API** to enable a model-specific bearer endpoint. Save the one-time key securely. A different version gets its own endpoint. To roll back, reactivate the earlier version and switch the client back to that URL and key.

![Two fitted regressors compared on the same validation rows](docs/comparison.png)

For a second workflow, open **Transactions** and use Isolation Forest. The flag field is a synthetic reference label, excluded from predictors. Inspect the score distribution and download the review CSV. For supervised comparison, switch to classification with flag as target. Risk scores are indicators for human review. Do not use them alone to make consequential decisions.

## Evaluation and reproducibility

With both processes running against a disposable local database, use a third activated terminal.

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 python -m pytest -q
python benchmark.py > benchmark-local.json
```

The tests cover all 16 estimator/task combinations, isolation, cancellation, token revocation, same-split comparison, input validation, unknown categories and leakage checks. The benchmark runs independently of PostgreSQL. Each candidate runs in its own CPU process with one OpenMP and BLAS thread.

### Measured example

Synthetic churn, 360 generated records, stratified 20% validation, seed 42. AMD EPYC 9V74 host, two CPU quota, 8 GiB container limit, Python 3.12.14. Timing covers warm in-process prediction including input conversion. Each batch size uses 100 timed calls after one warm-up. Network, database and artifact loading costs are excluded.

| Estimator | Accuracy | Macro F1 | Fit ms | Single p95 ms | Rows/s at batch 32 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Logistic regression | 0.847 | 0.800 | 2.809 | 5.291 | 8,454 |
| Random forest | 0.806 | 0.741 | 69.228 | 7.620 | 4,623 |
| LightGBM | 0.819 | 0.784 | 12.965 | 6.997 | 6,454 |
| XGBoost | 0.819 | 0.784 | 9.943 | 9.119 | 7,265 |

These measurements describe one synthetic split and one machine. The [raw results](docs/benchmark.json) include exact versions, file and split hashes, class metrics, peak process memory, artifact sizes and latency percentiles.

## Documentation

- [Requirements, architecture decisions, data model and staged roadmap](docs/design.md)
- [SQL schema](database/schema.sql)
- [API examples, limits, deployment and public release checklist](docs/api.md)
- [Synthetic data provenance](examples/README.md)
- [ML pipeline and interview guide](docs/interview.md)

The current server is intended for private local evaluation. It has no public hosting or GPU dependency. Review the release checklist before accepting untrusted workloads.
