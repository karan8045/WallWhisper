"""Versioned, strictly validated JSON import/export for surface profiles."""

from __future__ import annotations

import json
import math
import time
import uuid
from pathlib import Path
from typing import Any

PROFILE_SCHEMA_VERSION = 1
ALLOWED_SURFACE_TYPES = {"table", "wall", "notebook", "floor", "custom"}
ALLOWED_MODES = {
    "trackpad",
    "keyboard",
    "drawing",
    "music",
    "instruments",
    "custom_controls",
    "presentation",
}


class ProfileValidationError(ValueError):
    """Raised when an imported profile fails safety or schema validation."""


def validate_profile_dict(data: Any) -> dict[str, Any]:
    """Validate and sanitize a surface profile dictionary (never executes code)."""
    if not isinstance(data, dict):
        raise ProfileValidationError("Profile must be a JSON object.")

    version = data.get("schema_version", PROFILE_SCHEMA_VERSION)
    if not isinstance(version, int) or version > PROFILE_SCHEMA_VERSION:
        raise ProfileValidationError(f"Unsupported profile schema_version: {version!r}")

    name = str(data.get("name", "")).strip()
    if not name or len(name) > 120:
        raise ProfileValidationError("Profile 'name' must be a non-empty string (<= 120 chars).")

    surface_type = str(data.get("surface_type", "table")).lower()
    if surface_type not in ALLOWED_SURFACE_TYPES:
        raise ProfileValidationError(f"Invalid surface_type: {surface_type!r}")

    mode = str(data.get("mode", "trackpad")).lower()
    if mode not in ALLOWED_MODES:
        raise ProfileValidationError(f"Invalid mode: {mode!r}")

    corners = data.get("corners", [])
    if not isinstance(corners, list) or len(corners) != 4:
        raise ProfileValidationError("Profile 'corners' must be a list of exactly 4 [x, y] pairs.")

    clean_corners: list[list[float]] = []
    for idx, pt in enumerate(corners):
        if not isinstance(pt, (list, tuple)) or len(pt) != 2:
            raise ProfileValidationError(f"Corner {idx} must be a [x, y] pair.")
        x, y = pt[0], pt[1]
        if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
            raise ProfileValidationError(f"Corner {idx} coordinates must be numeric.")
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ProfileValidationError(f"Corner {idx} contains non-finite value.")
        clean_corners.append([float(x), float(y)])

    homography = data.get("homography")
    clean_homography = None
    if homography is not None:
        if not isinstance(homography, list) or len(homography) != 3:
            raise ProfileValidationError("Homography must be a 3x3 numeric matrix.")
        clean_homography = []
        for row in homography:
            if not isinstance(row, list) or len(row) != 3:
                raise ProfileValidationError("Homography rows must have length 3.")
            if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in row):
                raise ProfileValidationError("Homography entries must be finite numbers.")
            clean_homography.append([float(v) for v in row])

    priority = data.get("priority", 0)
    if not isinstance(priority, int):
        priority = 0

    contact_params = data.get("contact_params", {})
    if not isinstance(contact_params, dict):
        contact_params = {}

    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict):
        metadata = {}

    profile_id = str(data.get("id") or uuid.uuid4())
    return {
        "schema_version": PROFILE_SCHEMA_VERSION,
        "id": profile_id,
        "name": name,
        "surface_type": surface_type,
        "mode": mode,
        "priority": priority,
        "corners": clean_corners,
        "homography": clean_homography,
        "contact_params": {k: v for k, v in contact_params.items() if isinstance(k, str)},
        "metadata": {k: v for k, v in metadata.items() if isinstance(k, str)},
        "created_at": float(data.get("created_at", time.time())),
        "updated_at": time.time(),
    }


def export_profile_json(profile: dict[str, Any], destination: Path) -> Path:
    """Validate and export a profile to a portable JSON file."""
    clean = validate_profile_dict(profile)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return destination


def import_profile_json(source: Path) -> dict[str, Any]:
    """Load and strictly validate a profile JSON file."""
    text = source.read_text(encoding="utf-8")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProfileValidationError(f"Invalid JSON: {exc}") from exc
    return validate_profile_dict(parsed)
