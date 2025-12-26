# API and operator notes

Run the API and worker from the project root. The FastAPI explorer is at /docs and the schema is at /openapi.json. Browser writes use X-Builder with value 1, including registration. Set this header explicitly in scripts. Authenticate using the HttpOnly sid cookie, or use the issued bearer token exclusively for that version's prediction endpoint. Cookies last seven days. Writes require fixed-length bodies.

| Action | Routes | Contract |
| --- | --- | --- |
| Account | POST /auth/register, /auth/login, /auth/logout · GET /auth/me | JSON email and password (10–150 characters) for registration and login. Current profile returns workspace ID, algorithm catalogue and example names. |
| Samples | GET /examples/{key} | Public generated CSV |
| Datasets | POST /datasets/upload · GET /datasets · GET or DELETE /datasets/{id} | Multipart file field. Returns 201 with id and version. Detail includes checksum and profile. GET /datasets/{id}/statistics returns the same detail. |
| Train | POST /experiments or /training/jobs | Submit one common configuration. Returns 202 with experiment id and job IDs. |
| Monitor | GET /training/jobs and /training/jobs/{id} · POST /training/jobs/{id}/cancel | Poll a job until completed, failed or cancelled. Cancellation stops the child at the next supervisor check. |
| Compare | GET /experiments, /experiments/{id}, /experiments/compare?experiment={id} | Immutable configuration and completed candidates from one experiment |
| Registry | GET /models, /models/{id}, /models/{id}/versions · DELETE /models/{id} | ID equals job ID. Version history groups by dataset filename and algorithm. Check target and split before comparing. Deleting a model revokes its deployment. |
| Deploy | POST /models/{id}/deploy · GET /deployments and /deployments/{id} · DELETE /deployments/{id} | Returns id, token and path on activation. Repeating rotates the token. Deletion revokes bearer access. |
| Predict | POST /models/{id}/predict | rows array of 1–250 objects, exact feature names, null for missing. Returns model, version, predictions and elapsed_ms. |

## Train two candidates

```json
{
  "dataset":"<UUID from upload>",
  "task":"classification",
  "target":"churn",
  "features":["months","plan","monthly_fee","tickets"],
  "algorithms":["Logistic regression","XGBoost"],
  "holdout":0.2,
  "seed":42,
  "depth":5,
  "trees":60,
  "cv":false,
  "time":null
}
```

Use task regression for a numeric target or anomaly for Isolation forest. Anomaly target may be null or a separate numeric 0/1 indicator. Set contamination between 0.001 and 0.5. Set time to a numeric or parseable date column for chronological holdout. Exclude the time key and target from features. Random supervised splits optionally run three training-only CV folds.

## Call a deployed churn model

Copy the model path and token from the deployment panel. Keep tokens outside source control. Remote deployments require HTTPS.

```sh
curl -sS -X POST "http://127.0.0.1:8080/models/$MODEL_ID/predict" \
  -H "Authorization: Bearer $MODEL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"rows":[{"months":18,"plan":"North","monthly_fee":70,"tickets":2}]}'
```

Unauthorized sessions return 401, missing write headers 403, unavailable or foreign records 404, conflicting records 409, oversized bodies 413, invalid format 415, invalid configuration 422 and quota exhaustion 429. Failures after acceptance appear in job.error. List endpoints are unpaginated in this release.

## Limits and release checklist

The default installation has one supervisor and one fitting child at a time. Child limits are 100 CPU seconds, 120 wall seconds, 3 GiB virtual address space and 25 MB per saved artifact. Restarting marks interrupted jobs failed and retains queued jobs. Do not launch two supervisors. Each workspace can hold 25 CSV versions and submit 60 jobs per rolling day based on retained records. Prediction metering is best effort at 60 calls per model per minute. Per-process write throttles count IPs. The default directory stores originals and joblib pipelines separately from PostgreSQL. The API rechecks their SHA-256 against database records. Only locally generated artifacts are supported. Keep both stores private and trusted. A checksum cannot protect against an attacker controlling both stores.

- [ ] Run TLS at the edge, enable SECURE_COOKIES and restrict trusted forwarded headers. Disable public API docs if appropriate.
- [ ] Use least-privilege database roles, network isolation and separately sandboxed worker containers. The current resource-limited subprocess shares the host identity and database access.
- [ ] Move object keys to encrypted private storage. Back up database and objects consistently, test restoration and reconcile orphaned files. Same-name version counters reflect retained versions. Use UUIDs and checksums for permanent references.
- [ ] Implement account recovery, deletion and retention sweeps. Currently data remains until deleted. Dataset deletion cascades experiments, models, tokens and prediction logs. Backups require independent expiry.
- [ ] Add shared atomic quotas, pagination, queue leases, storage limits, drift monitoring and service load tests before multi-user production use.
- [ ] Provide consent, privacy notices, abuse contacts, onboarding and feedback. Require independent human review of any consequential use.
