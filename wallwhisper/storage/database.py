"""Thread-safe SQLite database layer with automatic migrations and recovery."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

from wallwhisper.core.config import AppConfig, get_data_dir
from wallwhisper.storage.migrations.v1 import MIGRATIONS

logger = logging.getLogger(__name__)


class Database:
    """Local SQLite store for settings, profiles, gestures, controls, and evaluations."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (get_data_dir() / "wallwhisper.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = self._open_and_migrate()

    def _open_and_migrate(self) -> sqlite3.Connection:
        try:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            self._apply_migrations(conn)
            return conn
        except sqlite3.DatabaseError:
            logger.exception("Database corrupted at %s; creating backup and reinitializing.", self.db_path)
            backup = self.db_path.with_suffix(f".corrupt-{int(time.time())}.bak")
            if self.db_path.exists():
                shutil.move(str(self.db_path), str(backup))
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._apply_migrations(conn)
            return conn

    def _apply_migrations(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at REAL NOT NULL);"
        )
        applied = {
            row["version"] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }
        for version, sql in MIGRATIONS:
            if version not in applied:
                conn.executescript(sql)
                conn.execute(
                    "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                    (version, time.time()),
                )
        conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # -- App config ---------------------------------------------------------

    def save_config(self, config: AppConfig) -> None:
        self.set_setting("app_config", config.to_dict())

    def load_config(self) -> AppConfig:
        raw = self.get_setting("app_config")
        if isinstance(raw, dict):
            return AppConfig.from_dict(raw)
        return AppConfig()

    def set_setting(self, key: str, value: Any) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO app_settings (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=excluded.updated_at
                """,
                (key, json.dumps(value), time.time()),
            )
            self._conn.commit()

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute(
                "SELECT value_json FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value_json"])
        except json.JSONDecodeError:
            return default

    # -- Surface profiles ---------------------------------------------------

    def upsert_surface_profile(self, profile: dict[str, Any]) -> None:
        now = time.time()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO surface_profiles
                    (id, name, surface_type, mode, priority, corners_json, homography_json,
                     contact_params_json, metadata_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    surface_type=excluded.surface_type,
                    mode=excluded.mode,
                    priority=excluded.priority,
                    corners_json=excluded.corners_json,
                    homography_json=excluded.homography_json,
                    contact_params_json=excluded.contact_params_json,
                    metadata_json=excluded.metadata_json,
                    updated_at=excluded.updated_at
                """,
                (
                    profile["id"],
                    profile["name"],
                    profile.get("surface_type", "table"),
                    profile.get("mode", "trackpad"),
                    int(profile.get("priority", 0)),
                    json.dumps(profile.get("corners", [])),
                    json.dumps(profile.get("homography")),
                    json.dumps(profile.get("contact_params", {})),
                    json.dumps(profile.get("metadata", {})),
                    float(profile.get("created_at", now)),
                    now,
                ),
            )
            self._conn.commit()

    def list_surface_profiles(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM surface_profiles ORDER BY priority DESC, updated_at DESC"
            ).fetchall()
        result: list[dict[str, Any]] = []
        for row in rows:
            result.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "surface_type": row["surface_type"],
                    "mode": row["mode"],
                    "priority": row["priority"],
                    "corners": json.loads(row["corners_json"]),
                    "homography": json.loads(row["homography_json"]) if row["homography_json"] else None,
                    "contact_params": json.loads(row["contact_params_json"]) if row["contact_params_json"] else {},
                    "metadata": json.loads(row["metadata_json"]) if row["metadata_json"] else {},
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                }
            )
        return result

    def delete_surface_profile(self, profile_id: str) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM surface_profiles WHERE id = ?", (profile_id,))
            self._conn.commit()

    # -- Generic JSON entity helpers ---------------------------------------

    def save_entity(self, table: str, entity_id: str, columns: dict[str, Any]) -> None:
        allowed = {
            "gesture_definitions",
            "custom_controls",
            "keyboard_layouts",
            "personalized_models",
            "accuracy_sessions",
            "drawing_projects",
            "instrument_configs",
            "camera_configs",
        }
        if table not in allowed:
            raise ValueError(f"Unsupported table: {table}")
        data = dict(columns)
        data["id"] = entity_id
        cols = ", ".join(data.keys())
        placeholders = ", ".join("?" for _ in data)
        updates = ", ".join(f"{c}=excluded.{c}" for c in data.keys() if c != "id")
        sql = f"INSERT INTO {table} ({cols}) VALUES ({placeholders}) ON CONFLICT(id) DO UPDATE SET {updates}"
        with self._lock:
            self._conn.execute(sql, tuple(data.values()))
            self._conn.commit()

    def list_entities(self, table: str) -> list[dict[str, Any]]:
        allowed = {
            "gesture_definitions",
            "custom_controls",
            "keyboard_layouts",
            "personalized_models",
            "accuracy_sessions",
            "drawing_projects",
            "instrument_configs",
            "camera_configs",
        }
        if table not in allowed:
            raise ValueError(f"Unsupported table: {table}")
        with self._lock:
            rows = self._conn.execute(f"SELECT * FROM {table}").fetchall()
        return [dict(r) for r in rows]

    def delete_entity(self, table: str, entity_id: str) -> None:
        allowed = {
            "gesture_definitions",
            "custom_controls",
            "keyboard_layouts",
            "personalized_models",
            "accuracy_sessions",
            "drawing_projects",
            "instrument_configs",
            "camera_configs",
        }
        if table not in allowed:
            raise ValueError(f"Unsupported table: {table}")
        with self._lock:
            self._conn.execute(f"DELETE FROM {table} WHERE id = ?", (entity_id,))
            self._conn.commit()

    def wipe_all_user_data(self) -> None:
        """Delete all locally stored calibration, gestures, models, drawings, and evaluations."""
        with self._lock:
            for table in (
                "app_settings",
                "camera_configs",
                "surface_profiles",
                "gesture_definitions",
                "custom_controls",
                "keyboard_layouts",
                "personalized_models",
                "accuracy_sessions",
                "drawing_projects",
                "instrument_configs",
            ):
                self._conn.execute(f"DELETE FROM {table}")
            self._conn.commit()
