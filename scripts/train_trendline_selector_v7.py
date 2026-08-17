"""Train the frozen V7 trendline selector with session-level validation.

The candidate generator is not fitted here. This script only learns how to
rank already causal geometric candidates using structured teacher reviews.
Every out-of-fold prediction is produced while its complete session is held
out, which prevents adjacent events from the same day leaking into training.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "artifacts" / "reports" / "trendline_teacher_v6" / "review_training_targets.csv"
MODEL_DIR = ROOT / "artifacts" / "models" / "trendline_teacher_v7"
REPORT_DIR = ROOT / "artifacts" / "reports" / "trendline_teacher_v7"
RANDOM_STATE = 23
THRESHOLD = 0.5


def feature_columns(frame: pd.DataFrame) -> list[str]:
    excluded = {"feature_window"}
    return [
        "teacher_score",
        *[column for column in frame if column.startswith("feature_") and column not in excluded],
    ]


def factories() -> dict[str, object]:
    return {
        "logistic_regression": make_pipeline(
            SimpleImputer(strategy="median"),
            StandardScaler(),
            LogisticRegression(
                C=0.20,
                class_weight="balanced",
                max_iter=4000,
                random_state=RANDOM_STATE,
            ),
        ),
        "random_forest": make_pipeline(
            SimpleImputer(strategy="median"),
            RandomForestClassifier(
                n_estimators=1000,
                max_depth=4,
                min_samples_leaf=3,
                max_features=0.60,
                class_weight="balanced_subsample",
                random_state=RANDOM_STATE,
                n_jobs=1,
            ),
        ),
        "extra_trees": make_pipeline(
            SimpleImputer(strategy="median"),
            ExtraTreesClassifier(
                n_estimators=1000,
                max_depth=4,
                min_samples_leaf=3,
                max_features=0.60,
                class_weight="balanced",
                random_state=RANDOM_STATE,
                n_jobs=1,
            ),
        ),
    }


def metric_values(y: np.ndarray, probability: np.ndarray) -> dict[str, object]:
    prediction = probability >= THRESHOLD
    matrix = confusion_matrix(y, prediction, labels=[0, 1])
    return {
        "roc_auc": float(roc_auc_score(y, probability)),
        "average_precision": float(average_precision_score(y, probability)),
        "balanced_accuracy": float(balanced_accuracy_score(y, prediction)),
        "precision": float(precision_score(y, prediction, zero_division=0)),
        "recall": float(recall_score(y, prediction, zero_division=0)),
        "f1": float(f1_score(y, prediction, zero_division=0)),
        "matthews_correlation": float(matthews_corrcoef(y, prediction)),
        "brier_score": float(brier_score_loss(y, probability)),
        "log_loss": float(log_loss(y, probability, labels=[0, 1])),
        "confusion_matrix_tn_fp_fn_tp": [int(value) for value in matrix.ravel()],
    }


def session_bootstrap_ci(
    y: np.ndarray,
    probability: np.ndarray,
    groups: np.ndarray,
    *,
    samples: int = 2000,
) -> dict[str, list[float]]:
    """95% intervals resampling complete sessions, never individual rows."""
    rng = np.random.default_rng(RANDOM_STATE)
    sessions = np.unique(groups)
    collected: dict[str, list[float]] = {
        "roc_auc": [],
        "average_precision": [],
        "balanced_accuracy": [],
    }
    for _ in range(samples):
        sampled = rng.choice(sessions, size=len(sessions), replace=True)
        indices = np.concatenate([np.flatnonzero(groups == session) for session in sampled])
        sampled_y = y[indices]
        if np.unique(sampled_y).size < 2:
            continue
        values = metric_values(sampled_y, probability[indices])
        for name in collected:
            collected[name].append(float(values[name]))
    return {
        name: [float(np.quantile(values, 0.025)), float(np.quantile(values, 0.975))]
        for name, values in collected.items()
    }


def feature_importance(model: object, names: list[str]) -> pd.DataFrame:
    estimator = model.steps[-1][1]
    if hasattr(estimator, "feature_importances_"):
        values = np.asarray(estimator.feature_importances_, dtype=float)
    elif hasattr(estimator, "coef_"):
        values = np.abs(np.asarray(estimator.coef_[0], dtype=float))
    else:
        values = np.full(len(names), np.nan)
    return pd.DataFrame({"feature": names, "importance": values}).sort_values(
        "importance", ascending=False
    )


def main() -> None:
    data = pd.read_csv(DATASET)
    names = feature_columns(data)
    x = data[names]
    y = data["selector_target"].astype(int).to_numpy()
    groups = data["session_day"].astype(str).to_numpy()
    evaluations: dict[str, dict[str, object]] = {}
    predictions: dict[str, np.ndarray] = {}

    for name, prototype in factories().items():
        oof = np.full(len(data), np.nan)
        folds: list[dict[str, object]] = []
        for held_out in sorted(np.unique(groups)):
            train = groups != held_out
            test = groups == held_out
            model = clone(prototype)
            model.fit(x.loc[train], y[train])
            probability = model.predict_proba(x.loc[test])[:, 1]
            oof[test] = probability
            fold_y = y[test]
            folds.append(
                {
                    "held_out_session": held_out,
                    "rows": int(test.sum()),
                    "positives": int(fold_y.sum()),
                    "correct": int(((probability >= THRESHOLD) == fold_y).sum()),
                }
            )
        aggregate = metric_values(y, oof)
        evaluations[name] = {
            "aggregate": aggregate,
            "session_bootstrap_95_ci": session_bootstrap_ci(y, oof, groups),
            "folds": folds,
        }
        predictions[name] = oof

    best = max(
        evaluations,
        key=lambda name: (
            evaluations[name]["aggregate"]["roc_auc"],
            evaluations[name]["aggregate"]["balanced_accuracy"],
        ),
    )
    final_model = clone(factories()[best])
    final_model.fit(x, y)
    dataset_hash = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    report = {
        "version": "trendline_teacher_v7",
        "evaluation_protocol": "leave-one-complete-session-out",
        "decision_threshold": THRESHOLD,
        "reviewed_sessions": int(np.unique(groups).size),
        "reviewed_rows": int(len(data)),
        "positive": int(y.sum()),
        "negative": int((y == 0).sum()),
        "selected_model": best,
        "selected_model_metrics": evaluations[best]["aggregate"],
        "all_models": evaluations,
        "dataset_sha256": dataset_hash,
        "warning": (
            "LOSO mide generalización entre las sesiones revisadas. No es el test final; "
            "ese debe ejecutarse sobre fechas completamente vírgenes."
        ),
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": final_model,
            "feature_names": names,
            "metrics": report,
            "version": report["version"],
        },
        MODEL_DIR / "selector.joblib",
    )
    scored = data[
        ["annotation_id", "session_day", "event_order", "decision", "selector_target"]
    ].copy()
    for name, probability in predictions.items():
        scored[f"oof_{name}"] = probability
    scored.to_csv(MODEL_DIR / "review_oof_predictions.csv", index=False)
    for name, prototype in factories().items():
        fitted = clone(prototype).fit(x, y)
        feature_importance(fitted, names).to_csv(
            MODEL_DIR / f"feature_importance_{name}.csv", index=False
        )
    (MODEL_DIR / "metrics.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    comparison = pd.DataFrame(
        {name: values["aggregate"] for name, values in evaluations.items()}
    ).T.reset_index(names="model")
    comparison.drop(columns=["confusion_matrix_tn_fp_fn_tp"]).to_csv(
        REPORT_DIR / "model_comparison.csv", index=False
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"[OK] Modelo: {MODEL_DIR / 'selector.joblib'}")
    print(f"[OK] Comparación: {REPORT_DIR / 'model_comparison.csv'}")


if __name__ == "__main__":
    main()
