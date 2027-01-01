import os
import re
import subprocess
import sys

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

import theme
from i18n import t


class _RuffScanWorker(QThread):
    finished_scan = pyqtSignal(int, list, object)

    def __init__(self, scan_id, file_path, parent=None):
        super().__init__(parent)
        self.scan_id = scan_id
        self.file_path = file_path

    def run(self):
        try:
            res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "ruff",
                    "check",
                    "--output-format=concise",
                    self.file_path,
                ],
                capture_output=True,
                text=True,
            )
            lines = (res.stdout + res.stderr).splitlines()
            pattern = re.compile(r"^(?:.*?:)?(\d+)(?::(\d+))?:\s*(.*)$")
            parsed = []

            for line in lines:
                m = pattern.search(line)
                if not m:
                    continue

                lineno = m.group(1)
                col = m.group(2) or "1"
                msg = m.group(3)
                code = msg.split()[0]

                text = re.sub(r"^\S+\s+(\[\*\]\s+)?", "", msg).replace("`", "'")
                text = text[:1].upper() + text[1:]

                is_error = code.startswith(("E9", "F821", "F822", "F823", "PLE"))
                kind = t("issues.kind.error") if is_error else t("issues.kind.warning")
                parsed.append((int(lineno), int(col), kind, is_error, text, code))

            self.finished_scan.emit(self.scan_id, parsed, None)
        except Exception as exc:
            self.finished_scan.emit(self.scan_id, [], exc)


class IssuesDialog(QDialog):
    def __init__(self, editor_view, parent=None):
        super().__init__(parent)
        self.editor_view = editor_view
        self.file_path = editor_view._current_file_path if editor_view else None
        self._scan_id = 0
        self._active_worker = None

        self.setWindowTitle(t("issues.title"))
        self.resize(750, 450)
        self.setStyleSheet("background-color: #1e1e1e; color: #cdd6f4;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        file_name = (
            os.path.basename(self.file_path) if self.file_path else t("issues.no_file")
        )
        header_label = QLabel(t("issues.header", file=file_name))
        header_label.setStyleSheet("font-size: 13px; color: #89b4fa;")
        layout.addWidget(header_label)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.verticalHeader().setVisible(False)
        self.table.setHorizontalHeaderLabels(
            [t("issues.col.pos"), t("issues.col.type"), t("issues.col.desc")]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        self.table.setStyleSheet(theme.issues)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self.jump_to_issue)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton(t("issues.rescan"))
        self.refresh_btn.setStyleSheet(
            "background-color: #313244; color: #cdd6f4; border: none; padding: 6px 14px; border-radius: 14px;"
        )
        self.refresh_btn.clicked.connect(self.run_scan)

        hint_lbl = QLabel(t("issues.hint"))
        hint_lbl.setStyleSheet("color: #6c7086; font-size: 11px;")

        self.close_btn = QPushButton(t("common.close"))
        self.close_btn.setStyleSheet(
            "background-color: #1f1f1f; color: #cdd6f4; border: none; padding: 6px 14px; border-radius: 4px;"
        )
        self.close_btn.clicked.connect(self.accept)

        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addWidget(hint_lbl)
        btn_layout.addStretch()
        btn_layout.addWidget(self.close_btn)
        layout.addLayout(btn_layout)

        self.run_scan()

    def closeEvent(self, event):
        self._scan_id += 1
        if self._active_worker and self._active_worker.isRunning():
            self._active_worker.quit()
            self._active_worker.wait(500)
        super().closeEvent(event)

    def run_scan(self):
        self.table.setRowCount(0)
        self._scan_id += 1
        current_scan = self._scan_id

        if not self.file_path or not os.path.exists(self.file_path):
            self.table.insertRow(0)
            item = QTableWidgetItem(t("issues.open_first"))
            item.setForeground(QColor("#f9e2af"))
            self.table.setItem(0, 2, item)
            return

        if not self.file_path.lower().endswith(".py"):
            self.table.insertRow(0)
            item = QTableWidgetItem(t("issues.not_python"))
            item.setForeground(QColor("#f9e2af"))
            self.table.setItem(0, 2, item)
            return

        self.refresh_btn.setEnabled(False)
        worker = _RuffScanWorker(current_scan, self.file_path, self)
        self._active_worker = worker

        def _on_finished(scan_id, parsed, err):
            if worker is self._active_worker:
                self._active_worker = None
            worker.deleteLater()
            if scan_id != self._scan_id:
                return
            self.refresh_btn.setEnabled(True)
            self.table.setRowCount(0)

            if err is not None:
                self.table.insertRow(0)
                item = QTableWidgetItem(t("issues.scan_error", err=err))
                item.setForeground(QColor("#f38ba8"))
                self.table.setItem(0, 2, item)
                return

            for row, (lineno, col, kind, is_error, text, code) in enumerate(parsed):
                self.table.insertRow(row)
                pos_item = QTableWidgetItem(f"{lineno}:{col}")
                pos_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                pos_item.setData(Qt.ItemDataRole.UserRole, (lineno, col))

                type_item = QTableWidgetItem(kind)
                type_item.setForeground(
                    QColor("#f38ba8") if is_error else QColor("#f9e2af")
                )

                msg_item = QTableWidgetItem(text)
                msg_item.setToolTip(f"Rule {code}")

                self.table.setItem(row, 0, pos_item)
                self.table.setItem(row, 1, type_item)
                self.table.setItem(row, 2, msg_item)

            if not parsed:
                self.table.insertRow(0)
                item = QTableWidgetItem(t("issues.none"))
                item.setForeground(QColor("#a6e3a1"))
                self.table.setItem(0, 2, item)

        worker.finished_scan.connect(_on_finished)
        worker.start()

    def jump_to_issue(self, index):
        row = index.row()
        pos_item = self.table.item(row, 0)
        if not pos_item or not self.editor_view:
            return
        data = pos_item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        lineno, col = data

        cursor = self.editor_view.text.textCursor()
        cursor.movePosition(cursor.MoveOperation.Start)
        cursor.movePosition(
            cursor.MoveOperation.Down, cursor.MoveMode.MoveAnchor, lineno - 1
        )
        cursor.movePosition(
            cursor.MoveOperation.Right, cursor.MoveMode.MoveAnchor, col - 1
        )
        self.editor_view.text.setTextCursor(cursor)
        self.editor_view.text.setFocus()
        self.accept()
