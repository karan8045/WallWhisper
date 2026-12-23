"""Unit tests for calibration validation, homography, mirroring, scaling, and multi-surface routing."""

from __future__ import annotations

import numpy as np

from wallwhisper.calibration.coordinate_mapper import CoordinateMapper, ScreenTarget
from wallwhisper.calibration.homography import compute_homography, project_point, validate_quad
from wallwhisper.calibration.surface_calibration import SurfaceCalibrationManager
from wallwhisper.core.config import SurfaceType
from wallwhisper.vision.surface_detector import detect_rectangular_surface


def test_valid_quad_and_homography_projection() -> None:
    corners = [(0.2, 0.2), (0.8, 0.2), (0.9, 0.8), (0.1, 0.8)]
    val = validate_quad(corners)
    assert val.valid
    assert val.area > 0.3
    H = compute_homography(corners)
    assert np.allclose(project_point(H, (0.2, 0.2)), (0.0, 0.0), atol=1e-3)
    assert np.allclose(project_point(H, (0.8, 0.2)), (1.0, 0.0), atol=1e-3)
    assert np.allclose(project_point(H, (0.9, 0.8)), (1.0, 1.0), atol=1e-3)
    assert np.allclose(project_point(H, (0.1, 0.8)), (0.0, 1.0), atol=1e-3)


def test_rejects_self_intersecting_quad() -> None:
    bowtie = [(0.2, 0.2), (0.8, 0.8), (0.8, 0.2), (0.2, 0.8)]
    val = validate_quad(bowtie)
    assert not val.valid


def test_rejects_collinear_and_tiny_quad() -> None:
    collinear = [(0.1, 0.1), (0.2, 0.2), (0.3, 0.3), (0.4, 0.4)]
    assert not validate_quad(collinear).valid
    tiny = [(0.1, 0.1), (0.11, 0.1), (0.11, 0.11), (0.1, 0.11)]
    assert not validate_quad(tiny).valid


def test_mirrored_coordinates_and_screen_scaling() -> None:
    mapper = CoordinateMapper(
        rotation_deg=90,
        flip_x=True,
        screen=ScreenTarget(left=100, top=50, width=1000, height=500, scale_factor=2.0),
    )
    sx, sy = mapper.to_screen(0.25, 0.5)
    # flip_x: (0.75, 0.5) -> rot90: (0.5, 0.75) -> screen: (600, 425)
    assert (sx, sy) == (600, 425)


def test_surface_boundary_detection() -> None:
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    frame[100:380, 140:500] = (230, 230, 230)
    corners = detect_rectangular_surface(frame)
    assert corners is not None
    assert len(corners) == 4
    assert corners[0][0] < corners[1][0]
    assert corners[0][1] < corners[3][1]


def test_multi_surface_priority_selection() -> None:
    mgr = SurfaceCalibrationManager()
    _, s_low = mgr.set_surface([(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)], name="Desk", priority=1)
    _, s_high = mgr.set_surface([(0.2, 0.2), (0.6, 0.2), (0.6, 0.6), (0.2, 0.6)], name="Notebook", surface_type=SurfaceType.NOTEBOOK, priority=10)
    assert s_low and s_high
    res_inner = mgr.resolve_point((0.4, 0.4))
    assert res_inner is not None and res_inner[0].name == "Notebook"
    res_outer = mgr.resolve_point((0.8, 0.8))
    assert res_outer is not None and res_outer[0].name == "Desk"
