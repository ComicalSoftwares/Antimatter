import subprocess
import os
import re
import shutil
import sys
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QHeaderView
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from i18n import t
import theme


class IssuesDialog(QDialog):
    def __init__(self, editor_view, parent=None):
        super().__init__(parent)
        self.editor_view = editor_view
        self.file_path = editor_view._current_file_path if editor_view else None

        self.setWindowTitle(t("issues.title"))
        self.resize(750, 450)
        self.setStyleSheet("background-color: #1e1e1e; color: #cdd6f4;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        file_name = os.path.basename(self.file_path) if self.file_path else t("issues.no_file")
        header_label = QLabel(t("issues.header", file=file_name))
        header_label.setStyleSheet("font-size: 13px; color: #89b4fa;")
        layout.addWidget(header_label)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.verticalHeader().setVisible(False)
        self.table.setHorizontalHeaderLabels([t("issues.col.pos"), t("issues.col.type"), t("issues.col.desc")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setStyleSheet(theme.issues)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self.jump_to_issue)
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        self.refresh_btn = QPushButton(t("issues.rescan"))
        self.refresh_btn.setStyleSheet("background-color: #313244; color: #cdd6f4; border: none; padding: 6px 14px; border-radius: 14px;")
        self.refresh_btn.clicked.connect(self.run_scan)

        hint_lbl = QLabel(t("issues.hint"))
        hint_lbl.setStyleSheet("color: #6c7086; font-size: 11px;")

        self.close_btn = QPushButton(t("common.close"))
        self.close_btn.setStyleSheet("background-color: #1f1f1f; color: #cdd6f4; border: none; padding: 6px 14px; border-radius: 4px;")
        self.close_btn.clicked.connect(self.accept)

        btn_layout.addWidget(self.refresh_btn)
        btn_layout.addWidget(hint_lbl)
        btn_layout.addStretch()
        btn_layout.addWidget(self.close_btn)
        layout.addLayout(btn_layout)

        self.run_scan()

    def run_scan(self):
        self.table.setRowCount(0)
        if not self.file_path or not os.path.exists(self.file_path):
            self.table.insertRow(0)
            item = QTableWidgetItem(t("issues.open_first"))
            item.setForeground(QColor("#f9e2af"))
            self.table.setItem(0, 2, item)
            return

        if not self.file_path.lower().endswith('.py'):
            self.table.insertRow(0)
            item = QTableWidgetItem(t("issues.not_python"))
            item.setForeground(QColor("#f9e2af"))
            self.table.setItem(0, 2, item)
            return

        try:
            ruff = ([shutil.which("ruff") or "ruff"] if getattr(sys, "frozen", False)
                    else [sys.executable, "-m", "ruff"])
            # Lint the editor buffer, so unsaved edits are included.
            res = subprocess.run(
                ruff + ["check", "--output-format=concise", "--stdin-filename", self.file_path, "-"],
                input=self.editor_view.text.toPlainText(), capture_output=True,
                encoding="utf-8", timeout=30)
            lines = (res.stdout + res.stderr).splitlines()

            row = 0
            # ruff exits 0 (clean) or 1 (issues found); anything else is a failure.
            failed = res.returncode not in (0, 1) or (res.returncode == 1 and not res.stdout.strip())
            if failed:
                raise RuntimeError(res.stderr.strip() or "ruff failed")
            pattern = re.compile(r'^(?:.*?:)?(\d+)(?::(\d+))?:\s*(.*)$')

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

                kind = t("issues.kind.error") if code.startswith(("E9", "F821", "F822", "F823", "PLE")) else t("issues.kind.warning")
                is_error = code.startswith(("E9", "F821", "F822", "F823", "PLE"))
                self.table.insertRow(row)
                pos_item = QTableWidgetItem(f"{lineno}:{col}")
                pos_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                pos_item.setData(Qt.ItemDataRole.UserRole, (int(lineno), int(col)))

                type_item = QTableWidgetItem(kind)
                type_item.setForeground(QColor("#f38ba8") if is_error else QColor("#f9e2af"))

                msg_item = QTableWidgetItem(text)
                msg_item.setToolTip(f"Rule {code}")

                self.table.setItem(row, 0, pos_item)
                self.table.setItem(row, 1, type_item)
                self.table.setItem(row, 2, msg_item)
                row += 1

            if row == 0:
                self.table.insertRow(0)
                item = QTableWidgetItem(t("issues.none"))
                item.setForeground(QColor("#a6e3a1"))
                self.table.setItem(0, 2, item)
        except Exception as e:
            self.table.insertRow(0)
            item = QTableWidgetItem(t("issues.scan_error", err=e))
            item.setForeground(QColor("#f38ba8"))
            self.table.setItem(0, 2, item)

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
        cursor.movePosition(cursor.MoveOperation.Down, cursor.MoveMode.MoveAnchor, lineno - 1)
        cursor.movePosition(cursor.MoveOperation.Right, cursor.MoveMode.MoveAnchor, col - 1)
        self.editor_view.text.setTextCursor(cursor)
        self.editor_view.text.setFocus()
        self.accept()