import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QStandardPaths, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

import theme
from i18n import t

BASE_DIR = Path(__file__).resolve().parent
_ACTIVE_WORKERS = set()

_PERCENT_RE = re.compile(r"(?<!\d)(\d{1,3})\s*%")
_FRACTION_RE = re.compile(r"\[(\d+)\s*/\s*(\d+)\]")

_BUILD_MILESTONES = (
    (
        re.compile(
            r"checking analysis|initializing module graph|collecting", re.IGNORECASE
        ),
        15,
    ),
    (re.compile(r"analyzing\b|looking for dynamic libraries", re.IGNORECASE), 35),
    (
        re.compile(r"processing (standard )?module|loading module hook", re.IGNORECASE),
        55,
    ),
    (re.compile(r"building pyz|building pkg|copying icon", re.IGNORECASE), 72),
    (
        re.compile(
            r"building exe|building (bundle|app)|appending archive", re.IGNORECASE
        ),
        88,
    ),
    (
        re.compile(
            r"completed successfully|successfully built|built wheel", re.IGNORECASE
        ),
        98,
    ),
    (re.compile(r"configuring done|generating done", re.IGNORECASE), 25),
    (re.compile(r"downloading|resolving dependencies", re.IGNORECASE), 30),
    (re.compile(r"compiling|building\b", re.IGNORECASE), 60),
    (re.compile(r"linking\b|installing collected packages", re.IGNORECASE), 85),
)

_TEXTBOX_STYLE = theme.code
_TEMPLATE_COMBO_STYLE = theme.settings
_BUTTON_RADIUS_RULE = "QPushButton, QPushButton:hover { border-radius: 14px; }"
_SECONDARY_BTN_STYLE = f"{theme.btn} {_BUTTON_RADIUS_RULE}"
_CLOSE_BTN_STYLE = f"{theme.close_btn} {_BUTTON_RADIUS_RULE}"
_PRIMARY_BTN_STYLE = (
    f"QPushButton, QPushButton:hover {{ background-color: {theme.LINK}; color: #1e1e1e; "
    f"font-weight: bold; border: none; padding: 8px 20px; border-radius: 14px; }}"
)
_COMPACT_PRIMARY_BTN_STYLE = (
    f"QPushButton, QPushButton:hover {{ background-color: {theme.LINK}; color: #1e1e1e; "
    f"font-weight: bold; border: none; padding: 6px 14px; border-radius: 14px; }}"
)
_FIELD_LABEL_STYLE = f"color: {theme.FG_BRIGHT}; font-weight: bold;"
_SECTION_LABEL_STYLE = f"color: {theme.FG_DIM}; font-size: 12px; font-weight: bold;"


def is_sandboxed() -> bool:
    return "FLATPAK_ID" in os.environ or Path("/.flatpak-info").exists()


def _templates_dir() -> Path:
    base = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppConfigLocation
    )
    path = Path(base or (BASE_DIR / ".config")) / "build_templates"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _slugify(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", name.strip()).strip("_")
    return cleaned or "template"


def list_templates() -> list[dict]:
    templates = []
    for p in sorted(_templates_dir().glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("name", p.stem)
                data.setdefault("command", "")
                data.setdefault("dest", "")
                data["_path"] = str(p)
                templates.append(data)
        except Exception:
            continue
    return templates


def save_template(
    name: str, command: str, dest: str = "", old_path: str | None = None
) -> Path:
    if old_path and Path(old_path).exists():
        try:
            Path(old_path).unlink()
        except OSError:
            pass
    target = _templates_dir() / f"{_slugify(name)}.json"
    payload = {
        "name": name.strip(),
        "command": command,
        "dest": dest.strip(),
    }
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


class StreamBuildWorker(QThread):
    log_line = pyqtSignal(str)
    finished_build = pyqtSignal(bool, int, str)

    def __init__(self, full_cmd: str, cwd: str, parent=None):
        super().__init__(parent)
        self.full_cmd = full_cmd
        self.cwd = cwd
        self._proc = None
        self._cancelled = False

    def cancel(self):
        self._cancelled = True
        proc = self._proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    def run(self):
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = 0x08000000

        try:
            self._proc = subprocess.Popen(
                self.full_cmd,
                shell=True,
                cwd=self.cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                env=env,
                **kwargs,
            )
            assert self._proc.stdout is not None
            for line in self._proc.stdout:
                if self._cancelled:
                    break
                self.log_line.emit(line.rstrip("\r\n"))

            rc = self._proc.wait()
            if self._cancelled:
                self.finished_build.emit(
                    False, rc if rc is not None else -1, t("build.cancelled")
                )
            elif rc == 0:
                self.finished_build.emit(True, 0, t("task.build.success"))
            else:
                self.finished_build.emit(False, rc, t("build.exit_code", code=rc))
        except Exception as exc:
            self.finished_build.emit(False, -1, str(exc))
        finally:
            self._proc = None


class TemplateEditorDialog(QDialog):
    def __init__(
        self, template: dict | None = None, default_dest: str = "", parent=None
    ):
        super().__init__(parent)
        self._template = template or {}
        self.result_template: dict | None = None

        self.setWindowTitle(
            t("build.template.edit_title")
            if template
            else t("build.template.new_title")
        )
        self.resize(560, 340)
        self.setStyleSheet(
            f"background-color: {theme.BG_ALT}; color: {theme.FG_BRIGHT};"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(8)

        self.name_edit = QLineEdit(self._template.get("name", ""))
        self.name_edit.setPlaceholderText(t("build.template.name_placeholder"))
        self.name_edit.setStyleSheet(_TEXTBOX_STYLE)

        dest_row = QHBoxLayout()
        dest_row.setSpacing(6)
        self.dest_edit = QLineEdit(self._template.get("dest", default_dest))
        self.dest_edit.setPlaceholderText(t("build.template.cwd_placeholder"))
        self.dest_edit.setStyleSheet(_TEMPLATE_COMBO_STYLE)
        browse_btn = QPushButton(t("build.browse"))
        browse_btn.setStyleSheet(_SECONDARY_BTN_STYLE)
        browse_btn.clicked.connect(self._pick_dest)
        dest_row.addWidget(self.dest_edit, 1)
        dest_row.addWidget(browse_btn)

        self.cmd_edit = QPlainTextEdit(self._template.get("command", ""))
        self.cmd_edit.setPlaceholderText(t("build.template.command_placeholder"))
        self.cmd_edit.setStyleSheet(_TEXTBOX_STYLE)

        name_lbl = QLabel(t("build.template.name"))
        name_lbl.setStyleSheet(_FIELD_LABEL_STYLE)
        cwd_lbl = QLabel(t("build.template.cwd"))
        cwd_lbl.setStyleSheet(_FIELD_LABEL_STYLE)
        cmd_lbl = QLabel(t("build.template.command"))
        cmd_lbl.setStyleSheet(_FIELD_LABEL_STYLE)

        form.addRow(name_lbl, self.name_edit)
        form.addRow(cwd_lbl, dest_row)
        form.addRow(cmd_lbl, self.cmd_edit)
        layout.addLayout(form)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        btns.addStretch()
        cancel_btn = QPushButton(t("common.close"))
        cancel_btn.setStyleSheet(_CLOSE_BTN_STYLE)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton(t("build.template.save"))
        save_btn.setStyleSheet(_COMPACT_PRIMARY_BTN_STYLE)
        save_btn.clicked.connect(self._save)
        btns.addWidget(cancel_btn)
        btns.addWidget(save_btn)
        layout.addLayout(btns)

    def _pick_dest(self):
        folder = QFileDialog.getExistingDirectory(
            self, t("task.choose_dest"), self.dest_edit.text()
        )
        if folder:
            self.dest_edit.setText(folder)

    def _save(self):
        name = self.name_edit.text().strip()
        cmd = self.cmd_edit.toPlainText().strip()
        if not name or not cmd:
            QMessageBox.warning(self, t("common.error"), t("build.template.required"))
            return
        saved_path = save_template(
            name=name,
            command=cmd,
            dest=self.dest_edit.text().strip(),
            old_path=self._template.get("_path"),
        )
        self.result_template = {
            "name": name,
            "command": cmd,
            "dest": self.dest_edit.text().strip(),
            "_path": str(saved_path),
        }
        self.accept()


class BuildManagerDialog(QDialog):
    def __init__(self, project_root: str | None = None, parent=None):
        super().__init__(parent)
        self.project_root = project_root or os.getcwd()
        self._templates: list[dict] = []
        self._worker: StreamBuildWorker | None = None
        self._build_started_at = 0.0
        self._progress_value = 0

        self.setWindowTitle(t("build.title"))
        self.resize(820, 540)
        self.setStyleSheet(
            f"background-color: {theme.BG_ALT}; color: {theme.FG_BRIGHT};"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        tpl_row = QHBoxLayout()
        tpl_row.setSpacing(6)
        tpl_lbl = QLabel(t("build.template"))
        tpl_lbl.setStyleSheet(_FIELD_LABEL_STYLE)
        tpl_row.addWidget(tpl_lbl)

        self.template_combo = QComboBox()
        self.template_combo.setStyleSheet(_TEMPLATE_COMBO_STYLE)
        self.template_combo.currentIndexChanged.connect(self._on_template_changed)

        self.import_btn = QPushButton(t("build.import_txt"))
        self.import_btn.setStyleSheet(_SECONDARY_BTN_STYLE)
        self.import_btn.clicked.connect(self.import_txt_template)

        self.new_btn = QPushButton(t("build.new"))
        self.new_btn.setStyleSheet(_SECONDARY_BTN_STYLE)
        self.new_btn.clicked.connect(self.create_template)

        self.edit_btn = QPushButton(t("build.edit"))
        self.edit_btn.setStyleSheet(_SECONDARY_BTN_STYLE)
        self.edit_btn.clicked.connect(self.edit_template)

        tpl_row.addWidget(self.template_combo, 1)
        tpl_row.addWidget(self.import_btn)
        tpl_row.addWidget(self.new_btn)
        tpl_row.addWidget(self.edit_btn)
        layout.addLayout(tpl_row)

        dest_row = QHBoxLayout()
        dest_row.setSpacing(6)
        dest_lbl = QLabel(t("build.dest"))
        dest_lbl.setStyleSheet(_FIELD_LABEL_STYLE)
        dest_row.addWidget(dest_lbl)

        self.dest_edit = QLineEdit(self.project_root)
        self.dest_edit.setStyleSheet(_TEMPLATE_COMBO_STYLE)
        dest_btn = QPushButton(t("build.browse"))
        dest_btn.setStyleSheet(_SECONDARY_BTN_STYLE)
        dest_btn.clicked.connect(self._browse_dest)
        dest_row.addWidget(self.dest_edit, 1)
        dest_row.addWidget(dest_btn)
        layout.addLayout(dest_row)

        logs_lbl = QLabel(t("build.logs"))
        logs_lbl.setStyleSheet(_SECTION_LABEL_STYLE)
        layout.addWidget(logs_lbl)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setStyleSheet(_TEXTBOX_STYLE)
        layout.addWidget(self.log_view, 1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet(theme.progress_bar)
        layout.addWidget(self.progress_bar)

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)
        self.status_label = QLabel(t("build.ready"))
        self.status_label.setStyleSheet(f"color: {theme.FG_DIM}; font-size: 12px;")

        self.cancel_btn = QPushButton(t("build.cancel"))
        self.cancel_btn.setStyleSheet(_CLOSE_BTN_STYLE)
        self.cancel_btn.clicked.connect(self.quit_builder)

        self.build_btn = QPushButton(t("build.action"))
        self.build_btn.setStyleSheet(_PRIMARY_BTN_STYLE)
        self.build_btn.clicked.connect(self.start_build)

        bottom_row.addWidget(self.status_label, 1)
        bottom_row.addWidget(self.cancel_btn)
        bottom_row.addWidget(self.build_btn)
        layout.addLayout(bottom_row)

        self.reload_templates()

    def reload_templates(self, select_path: str | None = None):
        self._templates = list_templates()
        self.template_combo.blockSignals(True)
        self.template_combo.clear()
        target_idx = 0
        for i, tpl in enumerate(self._templates):
            self.template_combo.addItem(tpl["name"], tpl)
            if select_path and tpl.get("_path") == select_path:
                target_idx = i
        self.template_combo.blockSignals(False)
        if self._templates:
            self.template_combo.setCurrentIndex(target_idx)
            self._on_template_changed(target_idx)
        else:
            self.edit_btn.setEnabled(False)

    def _on_template_changed(self, idx: int):
        has_tpl = 0 <= idx < len(self._templates)
        self.edit_btn.setEnabled(has_tpl)
        if has_tpl:
            tpl = self._templates[idx]
            if tpl.get("dest"):
                self.dest_edit.setText(tpl["dest"])

    def _browse_dest(self):
        folder = QFileDialog.getExistingDirectory(
            self, t("task.choose_dest"), self.dest_edit.text()
        )
        if folder:
            self.dest_edit.setText(folder)

    def create_template(self):
        dlg = TemplateEditorDialog(
            default_dest=self.dest_edit.text().strip(), parent=self
        )
        if dlg.exec() and dlg.result_template:
            self.reload_templates(select_path=dlg.result_template.get("_path"))

    def edit_template(self):
        idx = self.template_combo.currentIndex()
        if not (0 <= idx < len(self._templates)):
            return
        tpl = self._templates[idx]
        dlg = TemplateEditorDialog(template=tpl, parent=self)
        if dlg.exec() and dlg.result_template:
            self.reload_templates(select_path=dlg.result_template.get("_path"))

    def import_txt_template(self):
        path, _ = QFileDialog.getOpenFileName(
            self, t("task.choose_template"), "", "Text file (*.txt);;All files (*.*)"
        )
        if not path:
            return
        cmd = Path(path).read_text(encoding="utf-8").strip()
        if not cmd:
            return
        saved = save_template(Path(path).stem, cmd, self.dest_edit.text().strip())
        self.reload_templates(select_path=str(saved))

    def _set_determinate_progress(self, value: int):
        if self.progress_bar.maximum() == 0:
            self.progress_bar.setRange(0, 100)
        if value >= self._progress_value:
            self._progress_value = value
            self.progress_bar.setValue(value)

    def _on_log_line(self, line: str):
        self.log_view.appendPlainText(line)

        m_pct = _PERCENT_RE.search(line)
        if m_pct:
            val = int(m_pct.group(1))
            if 0 <= val <= 100:
                self._set_determinate_progress(val)
            return

        m_frac = _FRACTION_RE.search(line)
        if m_frac:
            done, total = int(m_frac.group(1)), int(m_frac.group(2))
            if total > 0 and done <= total:
                self._set_determinate_progress(int((done / total) * 100))
            return

        for pattern, pct in _BUILD_MILESTONES:
            if pattern.search(line) and pct > self._progress_value:
                self._set_determinate_progress(pct)
                return

    def start_build(self):
        if self._worker and self._worker.isRunning():
            return
        idx = self.template_combo.currentIndex()
        if not (0 <= idx < len(self._templates)):
            self.create_template()
            idx = self.template_combo.currentIndex()
            if not (0 <= idx < len(self._templates)):
                return

        tpl = self._templates[idx]
        cmd = (tpl.get("command") or "").strip()
        cwd = self.dest_edit.text().strip() or self.project_root
        if not os.path.isdir(cwd):
            QMessageBox.warning(self, t("common.error"), t("task.choose_dest"))
            return

        self.log_view.clear()
        self.log_view.appendPlainText(f"$ {cmd}\n")
        self._progress_value = 0
        self.progress_bar.setRange(0, 0)
        self.status_label.setText(t("build.status.running", name=tpl["name"]))
        self.build_btn.setEnabled(False)
        self._build_started_at = time.monotonic()

        worker = StreamBuildWorker(cmd, cwd, self)
        self._worker = worker
        _ACTIVE_WORKERS.add(worker)
        worker.log_line.connect(self._on_log_line)
        worker.finished_build.connect(self._on_build_finished)
        worker.start()

    def cancel_build(self):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()

    def quit_builder(self):
        self.cancel_build()
        self.reject()

    def _on_build_finished(self, success: bool, code: int, message: str):
        elapsed = time.monotonic() - self._build_started_at
        worker = self._worker
        self._worker = None
        if worker:
            _ACTIVE_WORKERS.discard(worker)
            worker.deleteLater()

        self.build_btn.setEnabled(True)
        self.progress_bar.setRange(0, 100)

        if success:
            self._progress_value = 100
            self.progress_bar.setValue(100)
            self.status_label.setText(t("build.status.done", elapsed=elapsed))
            self.log_view.appendPlainText(f"\n[OK] {message}")
        else:
            self.progress_bar.setValue(self._progress_value)
            self.status_label.setText(t("build.status.failed", code=code))
            self.log_view.appendPlainText(f"\n[ERR] {message}")

    def closeEvent(self, event):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(1000)
        super().closeEvent(event)


def open_builder(parent_window=None):
    root = None
    if parent_window and hasattr(parent_window, "get_project_root"):
        root = parent_window.get_project_root()
    dlg = BuildManagerDialog(project_root=root, parent=parent_window)
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    if parent_window is not None:
        parent_window._active_builder_dlg = dlg
    return dlg


def compile():
    open_builder(None)
