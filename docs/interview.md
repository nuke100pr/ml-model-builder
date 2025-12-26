# Engineering interview notes

**What prevents leakage?** The server rejects a target or chronological key in the input list. Exact duplicate rows are removed before partitioning. For a time split every row at the cutoff timestamp belongs to validation. Medians, categorical modes, scaling parameters and one-hot vocabulary are learned on training rows only. Cross-validation clones the whole pipeline inside each fold. The tests check a future-only category and an extreme numeric shift. Users must still exclude IDs and outcome proxies. Repeated entities need a group-aware split before relying on these scores.

**How do the models differ?** Logistic regression is a regularised linear classifier. Random forests average trees trained on resampled data. Gradient boosting builds trees sequentially against loss gradients. XGBoost and LightGBM use separate native CPU implementations. Their defaults and growth rules differ even with the same number of trees and maximum depth. Comparisons use identical validation indices, recorded by hash.

**Which metric matters?** Macro F1 gives classes equal weight. Inspect per-class recall when missed positive cases are costly. Binary ROC-AUC measures ranking for the second encoded class. MAE stays in the target's units and RMSE weights large errors more. R² can be negative. After selecting a configuration, evaluate once on a separate untouched dataset before claiming generalisation.

**What does cross-validation measure?** The optional three-fold diagnostic uses training data only. Classification reports accuracy and regression reports negative MAE, where a value closer to zero is better. Temporal splits and unsupervised training disable this option. Hyperparameters are manually selected. Tree count affects ensembles, depth affects tree learners and contamination controls the Isolation Forest threshold.

**Can importance explain causality?** No. Native tree importances reflect split usage, and absolute coefficients describe transformed variables. Permutation importance measures validation score decrease when one original column is shuffled. The app uses two repeats on up to 300 rows for cost control. Correlated inputs can mask each other.

**How are rare events handled?** Isolation Forest isolates unusual points with random splits. The service negates score_samples so higher scores mean more unusual inputs. Without labels it reports scores and flagged fraction only. A synthetic reference flag allows diagnostic metrics, not a claim of real fraud detection.

**How does a job become a prediction service?** A supervisor claims a queued row under a PostgreSQL lock. A resource-limited child prepares, fits and evaluates the pipeline. The registry publishes its digest, environment, scores and version. A deployment binds a hashed credential to that exact model. The API checks ownership or the deployment credential, verifies the artifact before deserialization, validates the input schema and calls the saved pipeline.

**What would change at scale?** Start with separate execution identities and a sandbox, worker leases with heartbeats, durable private bucket storage and atomic rate limits. Cache verified pipelines by digest after measuring memory and cold-load latency. Monitor input distribution and delayed labelled outcomes independently. GPU and adapter deployments need their own queues, hardware-aware benchmarks and rollback rules.

## Resume-ready description

Built a Python ML platform with FastAPI, PostgreSQL, pandas, NumPy, scikit-learn, XGBoost and LightGBM. Implemented asynchronous training, leakage-tested preprocessing, comparable validation metrics, versioned model storage and revocable prediction endpoints. Benchmarked four classifiers with reproducible dataset and split hashes.
