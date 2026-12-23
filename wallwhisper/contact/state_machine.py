"""10-state contact state machine with hysteresis, debouncing, dwell, and loss recovery."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from wallwhisper.core.config import ContactConfig, InteractionMode
from wallwhisper.core.event_bus import EventType, InteractionEvent


class ContactState(str, Enum):
    NO_HAND = "NO_HAND"
    HOVER = "HOVER"
    APPROACHING = "APPROACHING"
    TOUCH_CANDIDATE = "TOUCH_CANDIDATE"
    TOUCH_DOWN = "TOUCH_DOWN"
    HOLD = "HOLD"
    DRAG = "DRAG"
    TOUCH_UP = "TOUCH_UP"
    COOLDOWN = "COOLDOWN"
    TRACKING_LOST = "TRACKING_LOST"


@dataclass
class _HandTrack:
    state: ContactState = ContactState.NO_HAND
    last_seen: float = 0.0
    last_xy: tuple[float, float] = (0.0, 0.0)
    down_xy: tuple[float, float] = (0.0, 0.0)
    down_ts: float = 0.0
    last_tap_ts: float = -10.0
    last_tap_xy: tuple[float, float] = (0.0, 0.0)
    long_press_emitted: bool = False
    cooldown_until: float = 0.0
    dwell_anchor: tuple[float, float] = (0.0, 0.0)
    dwell_start_ts: float = 0.0
    dwell_fired: bool = False
    inside_surface: bool = False
    last_confidence: float = 0.0


class ContactStateMachine:
    """Converts continuous contact scores into debounced, standardized interaction events."""

    def __init__(self, config: ContactConfig) -> None:
        self.config = config
        self._tracks: dict[int, _HandTrack] = {}

    def get_state(self, hand_id: int) -> ContactState:
        tr = self._tracks.get(hand_id)
        return tr.state if tr else ContactState.NO_HAND

    def get_dwell_progress(self, hand_id: int, timestamp: float) -> float:
        tr = self._tracks.get(hand_id)
        if not tr or self.config.interaction_mode != InteractionMode.HOVER_DWELL or tr.dwell_fired:
            return 0.0
        elapsed = timestamp - tr.dwell_start_ts
        return max(0.0, min(1.0, elapsed / max(0.1, self.config.dwell_duration_s)))

    def update(
        self,
        *,
        hand_id: int,
        finger_id: int,
        surface_id: str,
        norm_x: float,
        norm_y: float,
        contact_score: float,
        confidence: float,
        method: str,
        velocity: tuple[float, float],
        timestamp: float,
        inside_surface: bool = True,
        tracking_lost_grace_s: float = 0.35,
        tracking_cancel_s: float = 1.0,
    ) -> list[InteractionEvent]:
        events: list[InteractionEvent] = []
        tr = self._tracks.setdefault(hand_id, _HandTrack(last_seen=timestamp))

        def emit(etype: EventType, **meta: object) -> None:
            events.append(
                InteractionEvent(
                    event_type=etype,
                    timestamp=timestamp,
                    hand_id=hand_id,
                    finger_id=finger_id,
                    surface_id=surface_id,
                    norm_x=norm_x,
                    norm_y=norm_y,
                    confidence=confidence,
                    method=method,
                    velocity=velocity,
                    metadata=dict(meta),
                )
            )

        def transition(new_state: ContactState) -> None:
            if tr.state != new_state:
                old = tr.state
                tr.state = new_state
                emit(EventType.STATE_CHANGE, old=old.value, new=new_state.value)

        tr.last_seen = timestamp
        tr.last_xy = (norm_x, norm_y)
        tr.last_confidence = confidence

        # Surface enter/leave events
        if inside_surface and not tr.inside_surface:
            tr.inside_surface = True
            emit(EventType.POINTER_ENTER)
        elif not inside_surface and tr.inside_surface:
            tr.inside_surface = False
            if tr.state in (ContactState.TOUCH_DOWN, ContactState.HOLD, ContactState.DRAG):
                if tr.state == ContactState.DRAG:
                    emit(EventType.DRAG_END)
                emit(EventType.TOUCH_UP)
                transition(ContactState.COOLDOWN)
                tr.cooldown_until = timestamp + self.config.cooldown_s
            emit(EventType.POINTER_LEAVE)
            return events

        if not inside_surface:
            return events

        emit(EventType.POINTER_MOVE)

        if tr.state in (ContactState.NO_HAND, ContactState.TRACKING_LOST):
            transition(ContactState.HOVER)
            tr.dwell_anchor = (norm_x, norm_y)
            tr.dwell_start_ts = timestamp
            tr.dwell_fired = False

        if tr.state == ContactState.COOLDOWN:
            if timestamp >= tr.cooldown_until:
                transition(ContactState.HOVER)
                tr.dwell_anchor = (norm_x, norm_y)
                tr.dwell_start_ts = timestamp
                tr.dwell_fired = False
            return events

        # Dwell / hover activation mode
        if self.config.interaction_mode == InteractionMode.HOVER_DWELL:
            dist = math.hypot(norm_x - tr.dwell_anchor[0], norm_y - tr.dwell_anchor[1])
            if dist > self.config.dwell_radius_norm:
                tr.dwell_anchor = (norm_x, norm_y)
                tr.dwell_start_ts = timestamp
                tr.dwell_fired = False
            elif not tr.dwell_fired and (timestamp - tr.dwell_start_ts) >= self.config.dwell_duration_s:
                tr.dwell_fired = True
                transition(ContactState.TOUCH_DOWN)
                emit(EventType.TOUCH_DOWN)
                emit(EventType.TAP, dwell=True)
                emit(EventType.TOUCH_UP)
                transition(ContactState.COOLDOWN)
                tr.cooldown_until = timestamp + self.config.cooldown_s
            return events

        # Hysteresis press / release logic for Pinch, Monocular Contact, Audio-Assisted
        press_thr = self.config.press_threshold
        release_thr = self.config.release_threshold
        # Safety gate: never trigger new press on very low detector confidence
        can_press = confidence >= 0.25

        pressed = can_press and contact_score >= press_thr
        approaching = can_press and (press_thr * 0.65 <= contact_score < press_thr)
        released = contact_score <= release_thr

        if tr.state == ContactState.HOVER:
            if pressed:
                transition(ContactState.TOUCH_CANDIDATE)
                tr.down_ts = timestamp
                tr.down_xy = (norm_x, norm_y)
            elif approaching:
                transition(ContactState.APPROACHING)

        elif tr.state == ContactState.APPROACHING:
            if pressed:
                transition(ContactState.TOUCH_CANDIDATE)
                tr.down_ts = timestamp
                tr.down_xy = (norm_x, norm_y)
            elif not approaching:
                transition(ContactState.HOVER)

        elif tr.state == ContactState.TOUCH_CANDIDATE:
            if released:
                transition(ContactState.HOVER)
            elif pressed and (timestamp - tr.down_ts) >= min(0.03, self.config.debounce_s * 0.35):
                transition(ContactState.TOUCH_DOWN)
                tr.down_ts = timestamp
                tr.down_xy = (norm_x, norm_y)
                tr.long_press_emitted = False
                emit(EventType.TOUCH_DOWN)

        elif tr.state == ContactState.TOUCH_DOWN:
            emit(EventType.TOUCH_MOVE)
            move_dist = math.hypot(norm_x - tr.down_xy[0], norm_y - tr.down_xy[1])
            held_s = timestamp - tr.down_ts
            if released:
                emit(EventType.TOUCH_UP)
                if held_s < self.config.long_press_s and move_dist < self.config.drag_distance_norm * 1.8:
                    emit(EventType.TAP)
                    if (
                        timestamp - tr.last_tap_ts <= self.config.double_tap_window_s
                        and math.hypot(norm_x - tr.last_tap_xy[0], norm_y - tr.last_tap_xy[1]) < 0.08
                    ):
                        emit(EventType.DOUBLE_TAP)
                        tr.last_tap_ts = -10.0
                    else:
                        tr.last_tap_ts = timestamp
                        tr.last_tap_xy = (norm_x, norm_y)
                transition(ContactState.COOLDOWN)
                tr.cooldown_until = timestamp + self.config.cooldown_s
            elif move_dist >= self.config.drag_distance_norm:
                transition(ContactState.DRAG)
                emit(EventType.DRAG_START)
                emit(EventType.DRAG_MOVE)
            elif held_s >= self.config.long_press_s:
                transition(ContactState.HOLD)
                if not tr.long_press_emitted:
                    tr.long_press_emitted = True
                    emit(EventType.LONG_PRESS)

        elif tr.state == ContactState.HOLD:
            emit(EventType.TOUCH_MOVE)
            move_dist = math.hypot(norm_x - tr.down_xy[0], norm_y - tr.down_xy[1])
            if released:
                emit(EventType.TOUCH_UP)
                transition(ContactState.COOLDOWN)
                tr.cooldown_until = timestamp + self.config.cooldown_s
            elif move_dist >= self.config.drag_distance_norm:
                transition(ContactState.DRAG)
                emit(EventType.DRAG_START)
                emit(EventType.DRAG_MOVE)

        elif tr.state == ContactState.DRAG:
            if released:
                emit(EventType.DRAG_END)
                emit(EventType.TOUCH_UP)
                transition(ContactState.COOLDOWN)
                tr.cooldown_until = timestamp + self.config.cooldown_s
            else:
                emit(EventType.DRAG_MOVE)

        return events

    def handle_missing_hands(
        self,
        active_hand_ids: set[int],
        timestamp: float,
        grace_s: float = 0.35,
        cancel_s: float = 1.0,
    ) -> list[InteractionEvent]:
        """Gracefully transition missing hands to TRACKING_LOST and release held actions."""
        events: list[InteractionEvent] = []
        for hid in list(self._tracks.keys()):
            if hid in active_hand_ids:
                continue
            tr = self._tracks[hid]
            dt = timestamp - tr.last_seen
            if dt >= grace_s and tr.state != ContactState.TRACKING_LOST:
                if tr.state == ContactState.DRAG:
                    events.append(
                        InteractionEvent(EventType.DRAG_END, timestamp=timestamp, hand_id=hid, norm_x=tr.last_xy[0], norm_y=tr.last_xy[1], method="tracking_loss")
                    )
                if tr.state in (ContactState.TOUCH_DOWN, ContactState.HOLD, ContactState.DRAG):
                    events.append(
                        InteractionEvent(EventType.TOUCH_UP, timestamp=timestamp, hand_id=hid, norm_x=tr.last_xy[0], norm_y=tr.last_xy[1], method="tracking_loss")
                    )
                tr.state = ContactState.TRACKING_LOST
                events.append(
                    InteractionEvent(EventType.STATE_CHANGE, timestamp=timestamp, hand_id=hid, metadata={"new": ContactState.TRACKING_LOST.value})
                )
            if dt >= cancel_s:
                del self._tracks[hid]
        return events

    def cancel_all(self, timestamp: float) -> list[InteractionEvent]:
        """Immediately release any held interactions (used by Emergency Stop)."""
        events: list[InteractionEvent] = []
        for hid, tr in list(self._tracks.items()):
            if tr.state == ContactState.DRAG:
                events.append(InteractionEvent(EventType.DRAG_END, timestamp=timestamp, hand_id=hid, method="emergency_stop"))
            if tr.state in (ContactState.TOUCH_DOWN, ContactState.HOLD, ContactState.DRAG):
                events.append(InteractionEvent(EventType.TOUCH_UP, timestamp=timestamp, hand_id=hid, method="emergency_stop"))
            tr.state = ContactState.NO_HAND
        self._tracks.clear()
        return events
