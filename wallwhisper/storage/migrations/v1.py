"""SQLite database migration definitions."""

from __future__ import annotations

MIGRATION_V1 = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS camera_configs (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    device_index INTEGER NOT NULL,
    config_json TEXT NOT NULL,
    intrinsics_json TEXT,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS surface_profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    surface_type TEXT NOT NULL,
    mode TEXT NOT NULL,
    priority INTEGER NOT NULL DEFAULT 0,
    corners_json TEXT NOT NULL,
    homography_json TEXT,
    contact_params_json TEXT,
    metadata_json TEXT,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS gesture_definitions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    action_json TEXT,
    samples_json TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS custom_controls (
    id TEXT PRIMARY KEY,
    surface_id TEXT NOT NULL,
    name TEXT NOT NULL,
    layout_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS keyboard_layouts (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    layout_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS personalized_models (
    id TEXT PRIMARY KEY,
    surface_id TEXT NOT NULL,
    model_type TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    model_json TEXT NOT NULL,
    sample_count INTEGER NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS accuracy_sessions (
    id TEXT PRIMARY KEY,
    surface_id TEXT,
    mode TEXT NOT NULL,
    results_json TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS drawing_projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    project_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS instrument_configs (
    id TEXT PRIMARY KEY,
    instrument_type TEXT NOT NULL,
    name TEXT NOT NULL,
    config_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""

MIGRATIONS: list[tuple[int, str]] = [
    (1, MIGRATION_V1),
]
