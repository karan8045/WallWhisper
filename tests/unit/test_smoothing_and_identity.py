"""Unit tests for One Euro/EMA/Kalman smoothing and persistent hand identity tracking."""

from __future__ import annotations

import numpy as np

from wallwhisper.vision.hand_identity import HandIdentityTracker
from wallwhisper.vision.smoothing import EMAFilter, KalmanFilter1D, OneEuroFilter


def test_smoothing_reduces_jitter() -> None:
    rng = np.random.default_rng(1)
    noisy = [0.5 + float(rng.normal(0.0, 0.02)) for _ in range(80)]
    oe = OneEuroFilter(min_cutoff=1.0, beta=0.01)
    ema = EMAFilter(alpha=0.25)
    kf = KalmanFilter1D()

    oe_out = [oe.filter(v, i * 0.033) for i, v in enumerate(noisy)]
    ema_out = [ema.filter(v, i * 0.033) for i, v in enumerate(noisy)]
    kf_out = [kf.filter(v, i * 0.033) for i, v in enumerate(noisy)]

    raw_std = float(np.std(noisy))
    assert float(np.std(oe_out)) < raw_std
    assert float(np.std(ema_out)) < raw_std
    assert float(np.std(kf_out)) < raw_std


def test_hand_identity_prevents_swap_on_crossing() -> None:
    tracker = HandIdentityTracker()
    ids_0 = tracker.assign([((0.2, 0.5), "Left"), ((0.8, 0.5), "Right")], 0.0)
    ids_1 = tracker.assign([((0.35, 0.5), "Left"), ((0.65, 0.5), "Right")], 0.1)
    # Crossed positions in reversed input order!
    ids_2 = tracker.assign([((0.45, 0.5), "Right"), ((0.55, 0.5), "Left")], 0.2)
    assert ids_0 == ids_1
    assert ids_2[0] == ids_0[1]
    assert ids_2[1] == ids_0[0]
