"""Live camera preview widget with crisp QPainter tracking, calibration, and zone overlays."""

from __future__ import annotations

import math

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QMouseEvent, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from wallwhisper.contact.state_machine import ContactState
from wallwhisper.core.application import ProcessedFrame
from wallwhisper.core.config import OverlayConfig
from wallwhisper.ui.themes.dark import PALETTE
from wallwhisper.vision.landmark_features import HAND_CONNECTIONS, INDEX_TIP


class CameraViewWidget(QWidget):
    """Renders camera frames with optional skeleton, surface bounds, dwell ring, and corner picking."""

    normalized_clicked = Signal(float, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(480, 270)
        self.overlays = OverlayConfig()
        self._qimage: QImage | None = None
        self._processed: ProcessedFrame | None = None
        self._surface_corners: list[tuple[float, float]] = []
        self._draft_corners: list[tuple[float, float]] = []
        self._pick_mode = False
        self._target_rect = QRectF()
        self._zone_rects: list[tuple[str, float, float, float, float]] = []
        self._gesture_flash = ""
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_pick_mode(self, enabled: bool) -> None:
        self._pick_mode = enabled

    def set_surface_corners(self, corners: list[tuple[float, float]]) -> None:
        self._surface_corners = list(corners)
        self.update()

    def set_draft_corners(self, corners: list[tuple[float, float]]) -> None:
        self._draft_corners = list(corners)
        self.update()

    def set_zones(self, zones: list[tuple[str, float, float, float, float]]) -> None:
        self._zone_rects = list(zones)
        self.update()

    def update_frame(self, pf: ProcessedFrame) -> None:
        self._processed = pf
        rgb = cv2.cvtColor(pf.frame_bgr, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        # Copy buffer so QImage owns its memory safely across threads
        self._qimage = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888).copy()
        if pf.gestures:
            self._gesture_flash = pf.gestures[-1].name.replace("_", " ").title()
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._target_rect.width() <= 0 or self._target_rect.height() <= 0:
            return
        pos = event.position()
        if not self._target_rect.contains(pos):
            return
        nx = (pos.x() - self._target_rect.left()) / self._target_rect.width()
        ny = (pos.y() - self._target_rect.top()) / self._target_rect.height()
        self.normalized_clicked.emit(max(0.0, min(1.0, nx)), max(0.0, min(1.0, ny)))

    def paintEvent(self, _event: object) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(PALETTE["bg"]))

        if self._qimage is None:
            p.setPen(QColor(PALETTE["muted"]))
            p.setFont(QFont("Inter", 13))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Waiting for camera stream…")
            p.end()
            return

        # Fit frame maintaining aspect ratio
        img_w, img_h = self._qimage.width(), self._qimage.height()
        scale = min(self.width() / max(1, img_w), self.height() / max(1, img_h))
        draw_w = img_w * scale
        draw_h = img_h * scale
        ox = (self.width() - draw_w) / 2.0
        oy = (self.height() - draw_h) / 2.0
        self._target_rect = QRectF(ox, oy, draw_w, draw_h)
        p.drawImage(self._target_rect, self._qimage)

        def to_px(nx: float, ny: float) -> QPointF:
            return QPointF(ox + nx * draw_w, oy + ny * draw_h)

        # Calibrated surface boundary
        if self.overlays.show_surface_bounds and len(self._surface_corners) == 4:
            poly = QPolygonF([to_px(x, y) for x, y in self._surface_corners])
            p.setPen(QPen(QColor(PALETTE["primary"]), 2.0))
            p.setBrush(QColor(110, 231, 249, 26))
            p.drawPolygon(poly)
            labels = ["TL", "TR", "BR", "BL"]
            for (cx, cy), lbl in zip(self._surface_corners, labels):
                pt = to_px(cx, cy)
                p.setBrush(QColor(PALETTE["primary"]))
                p.drawEllipse(pt, 5, 5)
                p.setPen(QColor(PALETTE["text"]))
                p.drawText(pt + QPointF(8, -6), lbl)

        # Draft calibration points
        if self._draft_corners:
            p.setPen(QPen(QColor(PALETTE["warning"]), 2.0, Qt.PenStyle.DashLine))
            for i, (cx, cy) in enumerate(self._draft_corners):
                pt = to_px(cx, cy)
                if i > 0:
                    p.drawLine(to_px(*self._draft_corners[i - 1]), pt)
                p.setBrush(QColor(PALETTE["warning"]))
                p.drawEllipse(pt, 6, 6)
                p.setPen(QColor(PALETTE["warning"]))
                p.drawText(pt + QPointF(8, -8), f"{i + 1}")

        # Optional overlay zone rectangles (in normalized surface coords mapped approx onto bounding quad)
        if self.overlays.show_zones and self._zone_rects:
            p.setPen(QPen(QColor(110, 231, 249, 130), 1.2))
            p.setBrush(QColor(17, 21, 29, 85))
            for lbl, x, y, w, h in self._zone_rects:
                r = QRectF(ox + x * draw_w, oy + y * draw_h, w * draw_w, h * draw_h)
                p.drawRoundedRect(r, 6, 6)
                p.setPen(QColor(PALETTE["text"]))
                p.setFont(QFont("Inter", 9))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, lbl)
                p.setPen(QPen(QColor(110, 231, 249, 130), 1.2))

        pf = self._processed
        if pf is None:
            p.end()
            return

        # Draw hands
        for hand in pf.hands:
            state = pf.contact_states.get(hand.hand_id, ContactState.HOVER)
            conf = pf.contact_confidences.get(hand.hand_id, hand.confidence)
            if state in (ContactState.TOUCH_DOWN, ContactState.HOLD, ContactState.DRAG):
                color = QColor(PALETTE["success"])
            elif state in (ContactState.APPROACHING, ContactState.TOUCH_CANDIDATE):
                color = QColor(PALETTE["warning"])
            elif state == ContactState.TRACKING_LOST:
                color = QColor(PALETTE["error"])
            else:
                color = QColor(PALETTE["primary"])

            lms = hand.filtered_landmarks
            if self.overlays.show_skeleton:
                p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 190), 2.0))
                for a, b in HAND_CONNECTIONS:
                    p.drawLine(to_px(lms[a][0], lms[a][1]), to_px(lms[b][0], lms[b][1]))

            if self.overlays.show_fingertips:
                tip = lms[INDEX_TIP]
                tp = to_px(tip[0], tip[1])
                p.setBrush(color)
                p.setPen(QPen(QColor("#FFFFFF"), 1.5))
                radius = 9 if state in (ContactState.TOUCH_DOWN, ContactState.DRAG) else 6
                p.drawEllipse(tp, radius, radius)

                # Dwell progress ring
                dp = pf.dwell_progress.get(hand.hand_id, 0.0)
                if dp > 0.02:
                    ring_r = 19
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(QColor(PALETTE["primary"]), 3.0))
                    p.drawArc(QRectF(tp.x() - ring_r, tp.y() - ring_r, ring_r * 2, ring_r * 2), 90 * 16, int(-dp * 360 * 16))

                if self.overlays.show_confidence:
                    p.setPen(QColor(PALETTE["text"]))
                    p.setFont(QFont("Inter", 10, QFont.Weight.DemiBold))
                    p.drawText(tp + QPointF(14, -10), f"{state.value} · {conf:.0%}")

            if self.overlays.show_motion_vectors:
                ts = hand.tips.get(INDEX_TIP)
                if ts and ts.speed > 0.05:
                    tp = to_px(ts.position[0], ts.position[1])
                    vx, vy = ts.velocity[0] * 60, ts.velocity[1] * 60
                    p.setPen(QPen(QColor(PALETTE["secondary"]), 2.5))
                    p.drawLine(tp, tp + QPointF(vx, vy))

            if self.overlays.show_palm_orientation:
                wpt = to_px(lms[0][0], lms[0][1])
                pn = hand.features.palm_normal
                p.setPen(QPen(QColor(PALETTE["secondary"]), 2.2))
                p.drawLine(wpt, wpt + QPointF(pn[0] * 55, pn[1] * 55))

        # Status badge (top-right)
        if self.overlays.show_status_badge and not self.overlays.presentation_mode:
            badge_text = "SYNTHETIC" if pf.synthetic else (f"TRACKING: {len(pf.hands)} HAND(S)" if pf.hands else "READY · NO HAND")
            badge_color = PALETTE["warning"] if pf.synthetic else (PALETTE["success"] if pf.hands else PALETTE["muted"])
            p.setPen(QPen(QColor(badge_color), 1.0))
            p.setBrush(QColor(9, 11, 16, 200))
            rect = QRectF(self._target_rect.right() - 180, self._target_rect.top() + 14, 166, 28)
            p.drawRoundedRect(rect, 14, 14)
            p.setPen(QColor(badge_color))
            p.setFont(QFont("Inter", 10, QFont.Weight.Bold))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, badge_text)

        if self._gesture_flash and pf.gestures:
            p.setBrush(QColor(139, 92, 246, 200))
            p.setPen(Qt.PenStyle.NoPen)
            grect = QRectF(self._target_rect.left() + 14, self._target_rect.top() + 14, 180, 30)
            p.drawRoundedRect(grect, 15, 15)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            p.drawText(grect, Qt.AlignmentFlag.AlignCenter, self._gesture_flash)

        if pf.drift_warning:
            p.setBrush(QColor(248, 113, 113, 215))
            p.setPen(Qt.PenStyle.NoPen)
            wrect = QRectF(self._target_rect.center().x() - 170, self._target_rect.bottom() - 46, 340, 32)
            p.drawRoundedRect(wrect, 12, 12)
            p.setPen(QColor("#FFFFFF"))
            p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            p.drawText(wrect, Qt.AlignmentFlag.AlignCenter, "Surface shift detected — recalibration advised")

        p.end()
