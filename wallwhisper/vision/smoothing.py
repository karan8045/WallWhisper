"""Configurable adaptive landmark smoothing: One Euro, EMA, and 2D/3D Kalman filters."""

from __future__ import annotations

import math
from typing import Protocol

import numpy as np

from wallwhisper.core.config import SmoothingMethod


class ScalarFilter(Protocol):
    def filter(self, value: float, timestamp: float) -> float: ...
    def reset(self) -> None: ...


class OneEuroFilter:
    """Casiez et al. (2012) adaptive low-pass filter balancing jitter and latency."""

    def __init__(
        self,
        min_cutoff: float = 1.4,
        beta: float = 0.08,
        d_cutoff: float = 1.0,
    ) -> None:
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self._x_prev: float | None = None
        self._dx_prev: float = 0.0
        self._t_prev: float | None = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * max(cutoff, 1e-4))
        return 1.0 / (1.0 + tau / max(dt, 1e-6))

    def filter(self, value: float, timestamp: float) -> float:
        if self._x_prev is None or self._t_prev is None:
            self._x_prev = value
            self._dx_prev = 0.0
            self._t_prev = timestamp
            return value
        dt = timestamp - self._t_prev
        if dt <= 1e-6:
            return self._x_prev
        dx = (value - self._x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        edx = a_d * dx + (1.0 - a_d) * self._dx_prev
        cutoff = self.min_cutoff + self.beta * abs(edx)
        a = self._alpha(cutoff, dt)
        x_hat = a * value + (1.0 - a) * self._x_prev
        self._x_prev = x_hat
        self._dx_prev = edx
        self._t_prev = timestamp
        return x_hat

    def reset(self) -> None:
        self._x_prev = None
        self._dx_prev = 0.0
        self._t_prev = None


class EMAFilter:
    """Simple exponential moving average filter."""

    def __init__(self, alpha: float = 0.35) -> None:
        self.alpha = max(0.01, min(1.0, float(alpha)))
        self._prev: float | None = None

    def filter(self, value: float, timestamp: float) -> float:
        if self._prev is None:
            self._prev = value
            return value
        self._prev = self.alpha * value + (1.0 - self.alpha) * self._prev
        return self._prev

    def reset(self) -> None:
        self._prev = None


class KalmanFilter1D:
    """Constant-velocity 1D Kalman filter (position, velocity)."""

    def __init__(self, process_noise: float = 1e-2, measurement_noise: float = 5e-2) -> None:
        self.q = float(process_noise)
        self.r = float(measurement_noise)
        self._x: np.ndarray | None = None
        self._p: np.ndarray = np.eye(2, dtype=np.float64)
        self._t_prev: float | None = None

    def filter(self, value: float, timestamp: float) -> float:
        if self._x is None or self._t_prev is None:
            self._x = np.array([value, 0.0], dtype=np.float64)
            self._p = np.eye(2, dtype=np.float64)
            self._t_prev = timestamp
            return value
        dt = max(1e-4, timestamp - self._t_prev)
        self._t_prev = timestamp
        F = np.array([[1.0, dt], [0.0, 1.0]], dtype=np.float64)
        Q = self.q * np.array([[dt**3 / 3.0, dt**2 / 2.0], [dt**2 / 2.0, dt]], dtype=np.float64)
        x_pred = F @ self._x
        P_pred = F @ self._p @ F.T + Q
        H = np.array([[1.0, 0.0]], dtype=np.float64)
        S = float((H @ P_pred @ H.T)[0, 0] + self.r)
        K = (P_pred @ H.T) / S
        innov = value - float((H @ x_pred)[0])
        self._x = x_pred + K[:, 0] * innov
        self._p = (np.eye(2) - K @ H) @ P_pred
        return float(self._x[0])

    def reset(self) -> None:
        self._x = None
        self._p = np.eye(2, dtype=np.float64)
        self._t_prev = None


class PointFilter:
    """3-axis filter for a single normalized landmark point (x, y, z)."""

    def __init__(
        self,
        method: SmoothingMethod = SmoothingMethod.ONE_EURO,
        *,
        min_cutoff: float = 1.4,
        beta: float = 0.08,
        d_cutoff: float = 1.0,
        ema_alpha: float = 0.35,
        kalman_process_noise: float = 1e-2,
        kalman_measurement_noise: float = 5e-2,
    ) -> None:
        def make() -> ScalarFilter:
            if method == SmoothingMethod.EMA:
                return EMAFilter(alpha=ema_alpha)
            if method == SmoothingMethod.KALMAN:
                return KalmanFilter1D(kalman_process_noise, kalman_measurement_noise)
            return OneEuroFilter(min_cutoff=min_cutoff, beta=beta, d_cutoff=d_cutoff)

        self._fx = make()
        self._fy = make()
        self._fz = make()

    def filter(self, point: tuple[float, float, float], timestamp: float) -> tuple[float, float, float]:
        return (
            self._fx.filter(point[0], timestamp),
            self._fy.filter(point[1], timestamp),
            self._fz.filter(point[2], timestamp),
        )

    def reset(self) -> None:
        self._fx.reset()
        self._fy.reset()
        self._fz.reset()


class LandmarkSmoother:
    """Maintains independent 3D filters for all 21 MediaPipe hand landmarks."""

    def __init__(
        self,
        method: SmoothingMethod = SmoothingMethod.ONE_EURO,
        num_landmarks: int = 21,
        **kwargs: float,
    ) -> None:
        self._filters = [PointFilter(method=method, **kwargs) for _ in range(num_landmarks)]

    def filter(
        self,
        landmarks: list[tuple[float, float, float]],
        timestamp: float,
    ) -> list[tuple[float, float, float]]:
        return [
            self._filters[i].filter(landmarks[i], timestamp)
            if i < len(self._filters)
            else landmarks[i]
            for i in range(len(landmarks))
        ]

    def reset(self) -> None:
        for f in self._filters:
            f.reset()
