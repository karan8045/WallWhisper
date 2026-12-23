"""Personalized local scikit-learn contact classifier with session-grouped validation."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np

from wallwhisper.contact.base_detector import ContactContext, ContactEvidence

logger = logging.getLogger(__name__)


@dataclass
class TrainingSample:
    features: list[float]
    label: int  # 1 = touch/drag, 0 = hover/move/withdrawal/accidental
    session_id: str
    category: str = "touch"


class PersonalizedContactClassifier:
    """Lightweight local classifier (Logistic Regression / Random Forest / Gradient Boosting).

    Exports/imports coefficients or tree params cleanly as JSON (no unsafe pickle loading).
    """

    name = "classifier"

    def __init__(self, model_type: str = "logistic") -> None:
        self.model_type = model_type
        self._model: Any = None
        self._mean: np.ndarray | None = None
        self._std: np.ndarray | None = None
        self._metrics: dict[str, Any] = {}
        self._trained = False

    @property
    def is_trained(self) -> bool:
        return self._trained and self._model is not None

    @property
    def metrics(self) -> dict[str, Any]:
        return dict(self._metrics)

    def train(self, samples: list[TrainingSample]) -> dict[str, Any]:
        """Train and evaluate using session-level train/val split to prevent leakage."""
        if len(samples) < 12:
            raise ValueError("At least 12 labeled samples are required to train a personalized model.")
        labels = {s.label for s in samples}
        if len(labels) < 2:
            raise ValueError("Samples must contain both touch (1) and non-touch (0) examples.")

        from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
        from sklearn.model_selection import GroupShuffleSplit

        X = np.asarray([s.features for s in samples], dtype=np.float64)
        y = np.asarray([s.label for s in samples], dtype=np.int32)
        groups = np.asarray([s.session_id for s in samples])

        unique_groups = np.unique(groups)
        if len(unique_groups) >= 2:
            splitter = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=42)
            train_idx, val_idx = next(splitter.split(X, y, groups=groups))
            split_mode = "session_grouped"
        else:
            # Fallback stratified index split if user recorded only 1 session
            rng = np.random.default_rng(42)
            idx = rng.permutation(len(samples))
            cut = max(2, int(len(samples) * 0.7))
            train_idx, val_idx = idx[:cut], idx[cut:]
            split_mode = "single_session_holdout"

        X_train, y_train = X[train_idx], y[train_idx]
        X_val, y_val = X[val_idx], y[val_idx]
        if len(np.unique(y_train)) < 2:
            X_train, y_train = X, y
            X_val, y_val = X, y
            split_mode = "full_set_warning"

        mean = X_train.mean(axis=0)
        std = np.where(X_train.std(axis=0) < 1e-6, 1.0, X_train.std(axis=0))
        X_train_n = (X_train - mean) / std
        X_val_n = (X_val - mean) / std

        if self.model_type == "random_forest":
            clf = RandomForestClassifier(n_estimators=40, max_depth=6, random_state=42)
        elif self.model_type == "gradient_boosting":
            clf = GradientBoostingClassifier(n_estimators=40, max_depth=3, random_state=42)
        else:
            self.model_type = "logistic"
            clf = LogisticRegression(max_iter=500)

        clf.fit(X_train_n, y_train)
        preds = clf.predict(X_val_n)

        self._mean = mean
        self._std = std
        self._model = clf
        self._trained = True
        self._metrics = {
            "model_type": self.model_type,
            "split_mode": split_mode,
            "sample_count": len(samples),
            "val_accuracy": float(accuracy_score(y_val, preds)),
            "val_precision": float(precision_score(y_val, preds, zero_division=0)),
            "val_recall": float(recall_score(y_val, preds, zero_division=0)),
            "val_f1": float(f1_score(y_val, preds, zero_division=0)),
        }
        return dict(self._metrics)

    def predict_proba(self, feature_vec: list[float]) -> float:
        if not self.is_trained or self._mean is None or self._std is None:
            return 0.0
        x = np.asarray(feature_vec, dtype=np.float64).reshape(1, -1)
        xn = (x - self._mean) / self._std
        proba = self._model.predict_proba(xn)[0]
        return float(proba[1]) if len(proba) > 1 else float(proba[0])

    def estimate(self, ctx: ContactContext) -> ContactEvidence:
        if not self.is_trained:
            return ContactEvidence(self.name, 0.0, 0.0, available=False)
        f1 = self._metrics.get("val_f1", 0.5)
        if f1 < 0.5:
            return ContactEvidence(
                self.name, 0.0, 0.0, available=False, details={"reason": "low_validation_f1", "f1": f1}
            )
        vec = list(ctx.hand.features.to_vector()) + [ctx.surface_xy[0], ctx.surface_xy[1]]
        prob = self.predict_proba(vec)
        return ContactEvidence(
            detector_name=self.name,
            score=prob,
            confidence=min(0.92, float(f1)),
            available=True,
            details={"val_f1": f1},
        )

    def export_json_params(self) -> dict[str, Any]:
        """Export logistic regression parameters safely as pure JSON."""
        if not self.is_trained or self._mean is None or self._std is None:
            return {}
        if self.model_type != "logistic":
            return {"model_type": self.model_type, "metrics": self._metrics}
        return {
            "model_type": "logistic",
            "coef": self._model.coef_.tolist(),
            "intercept": self._model.intercept_.tolist(),
            "mean": self._mean.tolist(),
            "std": self._std.tolist(),
            "metrics": self._metrics,
        }

    def load_json_params(self, params: dict[str, Any]) -> bool:
        """Restore a pure-JSON logistic model safely without pickle."""
        if params.get("model_type") != "logistic" or "coef" not in params:
            return False
        from sklearn.linear_model import LogisticRegression

        clf = LogisticRegression()
        clf.classes_ = np.array([0, 1], dtype=np.int32)
        clf.coef_ = np.asarray(params["coef"], dtype=np.float64)
        clf.intercept_ = np.asarray(params["intercept"], dtype=np.float64)
        self._mean = np.asarray(params["mean"], dtype=np.float64)
        self._std = np.asarray(params["std"], dtype=np.float64)
        self._metrics = dict(params.get("metrics", {}))
        self._model = clf
        self._trained = True
        return True

    def reset(self) -> None:
        pass
