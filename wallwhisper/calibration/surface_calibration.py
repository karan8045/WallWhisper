"""Multi-surface calibration manager supporting independent homographies & priorities."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from wallwhisper.calibration.homography import (
    ValidationResult,
    compute_homography,
    project_point,
    validate_quad,
)
from wallwhisper.core.config import SurfaceType


@dataclass
class CalibratedSurface:
    surface_id: str
    name: str
    surface_type: SurfaceType
    mode: str
    corners: list[tuple[float, float]]  # normalized [0,1] camera frame coords (TL,TR,BR,BL)
    homography: np.ndarray
    priority: int = 0
    contact_params: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def map_point(self, cam_norm_xy: tuple[float, float]) -> tuple[float, float]:
        return project_point(self.homography, cam_norm_xy)

    def contains(self, cam_norm_xy: tuple[float, float], margin: float = 0.04) -> tuple[bool, tuple[float, float]]:
        sx, sy = self.map_point(cam_norm_xy)
        inside = (-margin <= sx <= 1.0 + margin) and (-margin <= sy <= 1.0 + margin)
        return inside, (sx, sy)

    def to_profile_dict(self) -> dict[str, Any]:
        return {
            "id": self.surface_id,
            "name": self.name,
            "surface_type": self.surface_type.value,
            "mode": self.mode,
            "priority": self.priority,
            "corners": [[float(x), float(y)] for x, y in self.corners],
            "homography": self.homography.tolist(),
            "contact_params": self.contact_params,
            "metadata": self.metadata,
        }

    @classmethod
    def from_profile_dict(cls, data: dict[str, Any]) -> "CalibratedSurface":
        corners = [(float(p[0]), float(p[1])) for p in data["corners"]]
        if data.get("homography") is not None:
            H = np.asarray(data["homography"], dtype=np.float64)
        else:
            H = compute_homography(corners)
        return cls(
            surface_id=str(data["id"]),
            name=str(data["name"]),
            surface_type=SurfaceType(data.get("surface_type", "table")),
            mode=str(data.get("mode", "trackpad")),
            corners=corners,
            homography=H,
            priority=int(data.get("priority", 0)),
            contact_params=dict(data.get("contact_params", {})),
            metadata=dict(data.get("metadata", {})),
        )


class SurfaceCalibrationManager:
    """Manages one or more calibrated physical surfaces simultaneously."""

    def __init__(self) -> None:
        self._surfaces: dict[str, CalibratedSurface] = {}
        self._active_surface_id: str | None = None

    def set_surface(
        self,
        corners: list[tuple[float, float]],
        *,
        name: str = "Primary Surface",
        surface_type: SurfaceType = SurfaceType.TABLE,
        mode: str = "trackpad",
        priority: int = 0,
        surface_id: str | None = None,
    ) -> tuple[ValidationResult, CalibratedSurface | None]:
        validation = validate_quad(corners)
        if not validation.valid:
            return validation, None
        H = compute_homography(corners)
        sid = surface_id or str(uuid.uuid4())
        surface = CalibratedSurface(
            surface_id=sid,
            name=name,
            surface_type=surface_type,
            mode=mode,
            corners=list(corners),
            homography=H,
            priority=priority,
        )
        self._surfaces[sid] = surface
        self._active_surface_id = sid
        return validation, surface

    def load_surface(self, profile_dict: dict[str, Any]) -> CalibratedSurface:
        surface = CalibratedSurface.from_profile_dict(profile_dict)
        self._surfaces[surface.surface_id] = surface
        if self._active_surface_id is None:
            self._active_surface_id = surface.surface_id
        return surface

    def remove_surface(self, surface_id: str) -> None:
        self._surfaces.pop(surface_id, None)
        if self._active_surface_id == surface_id:
            self._active_surface_id = next(iter(self._surfaces), None)

    def get_active(self) -> CalibratedSurface | None:
        if self._active_surface_id and self._active_surface_id in self._surfaces:
            return self._surfaces[self._active_surface_id]
        return None

    def set_active(self, surface_id: str) -> bool:
        if surface_id in self._surfaces:
            self._active_surface_id = surface_id
            return True
        return False

    def list_surfaces(self) -> list[CalibratedSurface]:
        return sorted(self._surfaces.values(), key=lambda s: s.priority, reverse=True)

    def resolve_point(
        self,
        cam_norm_xy: tuple[float, float],
        margin: float = 0.04,
    ) -> tuple[CalibratedSurface, tuple[float, float]] | None:
        """Select the highest-priority surface containing a camera-normalized point."""
        for surface in self.list_surfaces():
            inside, mapped = surface.contains(cam_norm_xy, margin=margin)
            if inside:
                return surface, mapped
        return None

    def clear(self) -> None:
        self._surfaces.clear()
        self._active_surface_id = None
