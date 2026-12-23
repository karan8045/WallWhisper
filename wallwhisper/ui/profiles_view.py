"""Surface Profiles view with multi-surface switching, delete, and safe JSON import/export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from wallwhisper.core.application import WallWhisperEngine
from wallwhisper.storage.profiles import ProfileValidationError, export_profile_json, import_profile_json
from wallwhisper.ui.components.widgets import Card, section_header


class ProfilesView(QWidget):
    def __init__(self, engine: WallWhisperEngine, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.engine = engine
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)
        root.addWidget(section_header("Surface Profiles", "Manage saved calibrations, switch active surfaces, and import/export validated JSON profiles."))

        card = Card()
        cl = QVBoxLayout(card)
        self._list = QListWidget()
        cl.addWidget(self._list, 1)

        btns = QHBoxLayout()
        btn_activate = QPushButton("Activate Selected")
        btn_activate.setObjectName("PrimaryButton")
        btn_export = QPushButton("Export JSON")
        btn_import = QPushButton("Import JSON")
        btn_delete = QPushButton("Delete")
        btn_delete.setObjectName("DangerButton")
        btn_refresh = QPushButton("Refresh")

        btn_activate.clicked.connect(self._activate)
        btn_export.clicked.connect(self._export)
        btn_import.clicked.connect(self._import)
        btn_delete.clicked.connect(self._delete)
        btn_refresh.clicked.connect(self.refresh)

        for b in (btn_activate, btn_export, btn_import, btn_delete, btn_refresh):
            btns.addWidget(b)
        btns.addStretch()
        cl.addLayout(btns)
        self._status = QLabel("")
        self._status.setObjectName("Muted")
        cl.addWidget(self._status)
        root.addWidget(card, 1)
        self.refresh()

    def refresh(self) -> None:
        self._list.clear()
        active = self.engine.calibration.get_active()
        for s in self.engine.calibration.list_surfaces():
            marker = "★ " if (active and active.surface_id == s.surface_id) else "  "
            self._list.addItem(f"{marker}{s.name}  [{s.surface_type.value} · {s.mode}]  ({s.surface_id[:8]})")
        if self._list.count() == 0:
            self._list.addItem("No calibrated surfaces saved yet. Open Surface Calibration to create one.")

    def _selected_surface(self):
        surfaces = self.engine.calibration.list_surfaces()
        idx = self._list.currentRow()
        if 0 <= idx < len(surfaces):
            return surfaces[idx]
        return None

    def _activate(self) -> None:
        s = self._selected_surface()
        if s is None:
            return
        self.engine.calibration.set_active(s.surface_id)
        self.engine.config.active_profile_id = s.surface_id
        self.engine.db.save_config(self.engine.config)
        self.engine.state.update(active_surface_id=s.surface_id, active_surface_name=s.name, calibrated=True)
        self._status.setText(f"Activated '{s.name}'.")
        self.refresh()

    def _export(self) -> None:
        s = self._selected_surface()
        if s is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Surface Profile", f"{s.name}.json", "JSON (*.json)")
        if path:
            export_profile_json(s.to_profile_dict(), Path(path))
            self._status.setText(f"Exported to {path}")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Surface Profile", "", "JSON (*.json)")
        if not path:
            return
        try:
            clean = import_profile_json(Path(path))
            self.engine.calibration.load_surface(clean)
            self.engine.db.upsert_surface_profile(clean)
            self._status.setText(f"Imported '{clean['name']}'.")
            self.refresh()
        except ProfileValidationError as exc:
            QMessageBox.warning(self, "Invalid Profile", str(exc))

    def _delete(self) -> None:
        s = self._selected_surface()
        if s is None:
            return
        self.engine.calibration.remove_surface(s.surface_id)
        self.engine.db.delete_surface_profile(s.surface_id)
        self._status.setText(f"Deleted '{s.name}'.")
        self.refresh()
