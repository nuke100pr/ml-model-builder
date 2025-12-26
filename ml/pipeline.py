import hashlib
import platform
import resource
import time
from importlib.metadata import version

import numpy as np
import pandas as pd
from sklearn import metrics as M
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    IsolationForest,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

OPTIONS = {
    "classification": [
        "Logistic regression",
        "Decision tree",
        "Random forest",
        "XGBoost",
        "LightGBM",
        "Gradient boosting",
        "KNN",
        "SVM",
    ],
    "regression": [
        "Linear regression",
        "Decision tree",
        "Random forest",
        "XGBoost",
        "LightGBM",
        "Gradient boosting",
        "KNN",
    ],
    "anomaly": ["Isolation forest"],
}


class Invalid(ValueError):
    pass


def estimator(name, c):
    clf = c["task"] == "classification"
    seed, n, d = c["seed"], c["trees"], c["depth"]
    if name == "Isolation forest":
        return IsolationForest(
            n_estimators=n,
            random_state=seed,
            contamination=c["contamination"],
            n_jobs=1,
        )
    if name == "XGBoost":
        from xgboost import XGBClassifier, XGBRegressor

        return (XGBClassifier if clf else XGBRegressor)(
            random_state=seed, n_estimators=n, max_depth=d, n_jobs=1
        )
    if name == "LightGBM":
        from lightgbm import LGBMClassifier, LGBMRegressor

        return (LGBMClassifier if clf else LGBMRegressor)(
            random_state=seed, n_estimators=n, max_depth=d, n_jobs=1, verbosity=-1
        )
    if name == "SVM":
        return SVC(random_state=seed)
    if name == "KNN":
        return (KNeighborsClassifier if clf else KNeighborsRegressor)(n_neighbors=5)
    if name == "Decision tree":
        return (DecisionTreeClassifier if clf else DecisionTreeRegressor)(
            max_depth=d, random_state=seed
        )
    if name == "Random forest":
        return (RandomForestClassifier if clf else RandomForestRegressor)(
            n_estimators=n, max_depth=d, random_state=seed, n_jobs=1
        )
    if name == "Gradient boosting":
        return (GradientBoostingClassifier if clf else GradientBoostingRegressor)(
            n_estimators=n, max_depth=d, random_state=seed
        )
    return (
        LogisticRegression(max_iter=1000, random_state=seed)
        if clf
        else LinearRegression()
    )


def transform(x):
    numeric = list(x.select_dtypes("number"))
    cats = [k for k in x if k not in numeric]
    return ColumnTransformer(
        [
            (
                "number",
                make_pipeline(
                    SimpleImputer(strategy="median", keep_empty_features=True),
                    StandardScaler(),
                ),
                numeric,
            ),
            (
                "category",
                make_pipeline(
                    SimpleImputer(strategy="most_frequent", keep_empty_features=True),
                    OneHotEncoder(
                        handle_unknown="ignore", max_categories=24, sparse_output=False
                    ),
                ),
                cats,
            ),
        ],
        verbose_feature_names_out=True,
    )


def partition(df, c):
    task, target, cols = c["task"], c["target"], c["features"]
    data = df.drop_duplicates().copy()
    if len(data) < 20:
        raise Invalid("Need at least 20 distinct rows.")
    if target and data[target].isna().any():
        raise Invalid("Remove or correct missing target values.")
    if task == "classification" and not 2 <= data[target].nunique() <= 30:
        raise Invalid("Classification needs 2–30 classes.")
    if task == "regression" and (
        not pd.api.types.is_numeric_dtype(data[target]) or data[target].nunique() < 2
    ):
        raise Invalid("Choose a varying numeric target.")
    if task == "anomaly" and target and set(data[target].unique()) != {0, 1}:
        raise Invalid("Optional anomaly labels must use 0 and 1.")
    if c["time"]:
        key = c["time"]
        order = (
            data[key]
            if pd.api.types.is_numeric_dtype(data[key])
            else pd.to_datetime(data[key], errors="coerce", utc=True)
        )
        if order.isna().any():
            raise Invalid("Use a complete timestamp or numeric order column.")
        cut = order.sort_values().iloc[int(len(data) * (1 - c["holdout"]))]
        train, val = data[order < cut], data[order >= cut]
    else:
        try:
            train, val = train_test_split(
                data,
                test_size=c["holdout"],
                random_state=c["seed"],
                stratify=data[target] if task == "classification" else None,
            )
        except ValueError as exc:
            raise Invalid(
                "Too few rows in one or more classes. Change the split or add examples."
            ) from exc
    if min(len(train), len(val)) < 3:
        raise Invalid("Split leaves too few rows. Check timestamps and split size.")
    if task == "classification" and train[target].nunique() != data[target].nunique():
        raise Invalid("Some classes are absent from training.")
    if train[cols].isna().all().any():
        raise Invalid("A feature has no training values. Exclude it.")
    return train, val


def classification(y, p, labels):
    result = {
        "accuracy": M.accuracy_score(y, p),
        "precision": M.precision_score(y, p, average="macro", zero_division=0),
        "recall": M.recall_score(y, p, average="macro", zero_division=0),
        "f1": M.f1_score(y, p, average="macro", zero_division=0),
    }
    matrix = M.confusion_matrix(y, p, labels=range(len(labels)))
    values = M.precision_recall_fscore_support(
        y, p, average=None, labels=range(len(labels)), zero_division=0
    )
    return result, dict(
        labels=labels,
        matrix=matrix.tolist(),
        classes=[
            dict(
                label=k,
                precision=float(a),
                recall=float(b),
                f1=float(f),
                support=int(s),
            )
            for k, a, b, f, s in zip(labels, *values)
        ],
    )


def fit(df, c, name, stage):
    cols, target, task = c["features"], c["target"], c["task"]
    train, val = partition(df, c)
    x, v = train[cols], val[cols]
    auto = task == "anomaly"
    y, z = (train[target], val[target]) if target else (None, None)
    labels = None
    if task == "classification":
        enc = LabelEncoder().fit(y)
        labels = enc.classes_.tolist()
        y, z = enc.transform(y), enc.transform(z)
    pipe = make_pipeline(transform(x), estimator(name, c))
    stage("TRAINING")
    extra = {}
    if c["cv"]:
        if task == "classification" and min(np.bincount(y)) < 3:
            raise Invalid(
                "Three-fold validation needs three training examples per class."
            )
        extra["cv_scores"] = cross_val_score(
            pipe,
            x,
            y,
            cv=3,
            scoring="accuracy"
            if task == "classification"
            else "neg_mean_absolute_error",
            error_score="raise",
        ).tolist()
    start = time.perf_counter()
    features = pipe[0].fit_transform(x)
    prep = time.perf_counter() - start
    start = time.perf_counter()
    pipe[1].fit(features, y)
    duration = time.perf_counter() - start
    stage("EVALUATING")
    start = time.perf_counter()
    p = pipe.predict(v)
    elapsed = time.perf_counter() - start
    if auto:
        scores = -pipe.score_samples(v)
        p = (p == -1).astype(int)
        metrics = {
            "flagged_fraction": float(p.mean()),
            "mean_score": float(scores.mean()),
        }
        extra["review"] = [
            {"row": int(idx) + 1, "score": float(score), "flag": int(flag)}
            for idx, score, flag in zip(val.index, scores, p)
        ]
        if target:
            stats, matrix = classification(z, p, [0, 1])
            metrics.update(stats)
            extra.update(matrix)
            if z.nunique() == 2:
                metrics["auc"] = M.roc_auc_score(z, scores)
    elif task == "classification":
        metrics, matrix = classification(z, p, labels)
        extra.update(matrix)
        if len(labels) == 2 and len(np.unique(z)) == 2:
            metrics["auc"] = M.roc_auc_score(
                z,
                pipe.predict_proba(v)[:, 1]
                if hasattr(pipe, "predict_proba")
                else pipe.decision_function(v),
            )
    else:
        metrics = dict(
            mae=M.mean_absolute_error(z, p),
            mse=M.mean_squared_error(z, p),
            rmse=M.root_mean_squared_error(z, p),
            r2=M.r2_score(z, p),
        )
    model = pipe[1]
    if hasattr(model, "feature_importances_") or hasattr(model, "coef_"):
        weights = (
            model.feature_importances_
            if hasattr(model, "feature_importances_")
            else np.abs(model.coef_).reshape(-1, features.shape[1]).mean(axis=0)
        )
        extra["native"] = sorted(
            zip(pipe[0].get_feature_names_out().tolist(), [float(i) for i in weights]),
            key=lambda a: -a[1],
        )[:20]
    if not auto:
        imp = permutation_importance(
            pipe,
            v,
            z,
            random_state=c["seed"],
            n_repeats=2,
            max_samples=min(len(v), 300),
            scoring="accuracy"
            if task == "classification"
            else "neg_mean_absolute_error",
        )
        extra["permutation"] = sorted(
            zip(cols, imp.importances_mean.tolist()), key=lambda a: -a[1]
        )
    extra.update(
        scores={k: float(i) for k, i in metrics.items()},
        train_rows=len(x),
        validation_rows=len(v),
        split_hash=hashlib.sha256(val.index.to_numpy().tobytes()).hexdigest(),
        preprocess_s=prep,
        fit_s=duration,
        batch_ms=elapsed * 1000,
        rows_s=len(v) / elapsed,
        peak_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
    )
    env = {
        k: version(k)
        for k in [
            "scikit-learn",
            "numpy",
            "pandas",
            "lightgbm",
            "xgboost-cpu",
            "joblib",
        ]
    }
    env["python"] = platform.python_version()
    return (
        dict(
            pipe=pipe,
            labels=labels,
            cols=cols,
            numeric=list(x.select_dtypes("number")),
            task=task,
        ),
        extra,
        env,
    )


def predict(bundle, rows):
    cols = bundle["cols"]
    if any(set(r) != set(cols) for r in rows):
        raise Invalid("Supply exactly the trained feature names.")
    df = pd.DataFrame(rows, columns=cols)
    for k in cols:
        if k in bundle["numeric"]:
            try:
                df[k] = pd.to_numeric(df[k], errors="raise").astype(float)
            except (TypeError, ValueError) as exc:
                raise Invalid(f"Expected numbers for {k}.") from exc
            if np.isinf(df[k]).any():
                raise Invalid("Numbers must be finite.")
        else:
            df[k] = (
                df[k].map(lambda x: str(x) if pd.notna(x) else np.nan).astype(object)
            )
    pipe = bundle["pipe"]
    results = pipe.predict(df).tolist()
    if bundle["labels"]:
        return [bundle["labels"][i] for i in results]
    if bundle["task"] == "anomaly":
        return [
            dict(flag=p == -1, score=float(s))
            for p, s in zip(results, -pipe.score_samples(df))
        ]
    return results
