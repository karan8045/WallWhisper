"""Safe local storage for personalized ML model parameters (no untrusted pickle)."""

from __future__ import annotations

import json
import time
from typing import Any

from wallwhisper.storage.database import Database


class ModelStorage:
    """Stores serialized scikit-learn contact models safely via JSON inside SQLite."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def save_model(
        self,
        surface_id: str,
        model_type: str,
        params: dict[str, Any],
        metrics: dict[str, Any],
        sample_count: int,
    ) -> str:
        model_id = f"contact_model_{surface_id}"
        self._db.save_entity(
            "personalized_models",
            model_id,
            {
                "surface_id": surface_id,
                "model_type": model_type,
                "metrics_json": json.dumps(metrics),
                "model_json": json.dumps(params),
                "sample_count": int(sample_count),
                "updated_at": time.time(),
            },
        )
        return model_id

    def load_model(self, surface_id: str) -> dict[str, Any] | None:
        model_id = f"contact_model_{surface_id}"
        for row in self._db.list_entities("personalized_models"):
            if row["id"] == model_id:
                return {
                    "id": row["id"],
                    "surface_id": row["surface_id"],
                    "model_type": row["model_type"],
                    "metrics": json.loads(row["metrics_json"]),
                    "params": json.loads(row["model_json"]),
                    "sample_count": row["sample_count"],
                    "updated_at": row["updated_at"],
                }
        return None

    def delete_model(self, surface_id: str) -> None:
        self._db.delete_entity("personalized_models", f"contact_model_{surface_id}")
