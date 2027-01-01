import hashlib
import html
import os
import subprocess
from pathlib import Path

from PyQt6.QtCore import QPointF, QSettings, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import theme
from i18n import t

BASE_DIR = Path(__file__).resolve().parent
ICON_PATH = str(BASE_DIR / "AppIcon.png")
DEFAULT_BRANCH_LABEL = "Default (main/master)"


class _GitWorker(QThread):
    completed = pyqtSignal(object, object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self._fn = fn

    def run(self):
        try:
            result = self._fn()
            self.completed.emit(result, None)
        except Exception as exc:
            self.completed.emit(None, exc)


class PillBranchComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("popupOpen", "false")

    def _set_popup_open(self, is_open: bool):
        self.setProperty("popupOpen", "true" if is_open else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def showPopup(self):
        self._set_popup_open(True)
        super().showPopup()

    def hidePopup(self):
        super().hidePopup()
        self._set_popup_open(False)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        drop_w = 28
        cx = self.width() - drop_w / 2.0 - 2.0
        cy = self.height() / 2.0

        pen = QPen(QColor("#cdd6f4"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)

        dx = 4.2
        dy = 2.4
        painter.drawPolyline(
            [
                QPointF(cx - dx, cy - dy),
                QPointF(cx, cy + dy),
                QPointF(cx + dx, cy - dy),
            ]
        )
        painter.end()


class GitManagerDialog(QDialog):
    def __init__(self, project_dir=None, parent=None):
        super().__init__(parent)
        self.project_dir = os.path.abspath(project_dir or os.getcwd())
        self.settings = QSettings("ComicalSoftwares", "Antimatter")
        self._syncing_branches = False
        self._current_branch = DEFAULT_BRANCH_LABEL
        self._workers = []

        self.setWindowTitle(t("git.title", name=os.path.basename(self.project_dir)))
        self.resize(800, 550)
        self.setStyleSheet("background-color: #1e1e1e; color: #cdd6f4;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(theme.git_tab)

        self.init_status_tab()
        self.init_log_tab()
        self.init_remote_tab()

        layout.addWidget(self.tabs)

        bottom_layout = QHBoxLayout()
        repo_lbl = QLabel(t("git.repo_label", path=self.project_dir))
        repo_lbl.setStyleSheet("color: #6c7086; font-size: 11px;")
        close_btn = QPushButton(t("common.close"))
        close_btn.setStyleSheet(
            "background-color: #1f1f1f; color: #cdd6f4; border: none; padding: 6px 14px; border-radius: 4px;"
        )
        close_btn.clicked.connect(self.accept)

        bottom_layout.addWidget(repo_lbl)
        bottom_layout.addStretch()
        bottom_layout.addWidget(close_btn)
        layout.addLayout(bottom_layout)

        self.refresh_branches()
        self.refresh_status()

    def closeEvent(self, event):
        for w in list(self._workers):
            if w.isRunning():
                w.quit()
                w.wait(1000)
        super().closeEvent(event)

    def _run_async(self, fn, on_done=None, on_error=None):
        worker = _GitWorker(fn, self)
        self._workers.append(worker)

        def _handle(result, err):
            if worker in self._workers:
                self._workers.remove(worker)
            worker.deleteLater()
            if err is not None:
                if on_error:
                    on_error(err)
                else:
                    msg = (
                        getattr(err, "stderr", None)
                        or getattr(err, "stdout", None)
                        or str(err)
                    )
                    QMessageBox.critical(self, t("common.error"), msg)
            elif on_done:
                on_done(result)

        worker.completed.connect(_handle)
        worker.start()

    def _git_cmd(self, args):
        return subprocess.run(
            ["git", *args],
            cwd=self.project_dir,
            text=True,
            capture_output=True,
            check=True,
        )

    def _repo_settings_key(self):
        norm = os.path.normcase(os.path.realpath(self.project_dir))
        digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
        return f"git/last_branch/{digest}"

    def _remembered_branch(self):
        val = self.settings.value(self._repo_settings_key(), "", type=str)
        return val.strip() if val else ""

    def _save_branch(self, branch):
        branch = (branch or "").strip()
        if branch:
            self._current_branch = branch
            self.settings.setValue(self._repo_settings_key(), branch)

    def _fetch_branch_state_sync(self):
        current = None
        try:
            res = self._git_cmd(["branch", "--show-current"])
            branch = res.stdout.strip()
            if branch:
                current = branch
        except subprocess.CalledProcessError:
            current = None

        if not current:
            try:
                res = self._git_cmd(["rev-parse", "--abbrev-ref", "HEAD"])
                ref = res.stdout.strip()
                if ref and ref != "HEAD":
                    current = ref
            except subprocess.CalledProcessError:
                pass

        branches = []
        try:
            res = self._git_cmd(["branch", "--format=%(refname:short)"])
            for line in res.stdout.splitlines():
                name = line.strip()
                if name and name not in branches:
                    branches.append(name)
        except subprocess.CalledProcessError:
            pass

        default_main = "main"
        for candidate in ("main", "master"):
            if candidate in branches:
                default_main = candidate
                break
        else:
            try:
                refs = self._git_cmd(["show-ref"]).stdout
                for candidate in ("main", "master"):
                    if (
                        f"refs/heads/{candidate}" in refs
                        or f"refs/remotes/origin/{candidate}" in refs
                    ):
                        default_main = candidate
                        break
            except subprocess.CalledProcessError:
                pass

        return {
            "current": current,
            "branches": branches,
            "default_main": default_main,
        }

    def _resolve_branch(self, branch_or_label, state=None):
        val = (branch_or_label or "").strip()
        if not val or val == DEFAULT_BRANCH_LABEL:
            if state and state.get("default_main"):
                return state["default_main"]
            branches = (state or {}).get("branches") or []
            for candidate in ("main", "master"):
                if candidate in branches:
                    return candidate
            return "main"
        return val

    def refresh_branches(self, preferred_branch=None):
        remembered = self._remembered_branch()
        raw_target = (
            (preferred_branch or "").strip()
            or remembered
            or self._current_branch
            or DEFAULT_BRANCH_LABEL
        )

        def _apply_state(state):
            git_active = state.get("current")
            local_branches = state.get("branches") or []

            chosen_raw = (
                (preferred_branch or "").strip()
                or remembered
                or (git_active or "").strip()
                or self._current_branch
                or DEFAULT_BRANCH_LABEL
            )

            items = [DEFAULT_BRANCH_LABEL]
            for b in local_branches:
                if b not in items:
                    items.append(b)
            if chosen_raw not in items:
                items.append(chosen_raw)

            self._syncing_branches = True
            try:
                self.branch_combo.clear()
                self.branch_combo.addItems(items)
                idx = self.branch_combo.findText(chosen_raw)
                if idx >= 0:
                    self.branch_combo.setCurrentIndex(idx)
                else:
                    self.branch_combo.setCurrentText(chosen_raw)
            finally:
                self._syncing_branches = False

            self._current_branch = chosen_raw
            if git_active:
                self._save_branch(
                    git_active
                    if chosen_raw != DEFAULT_BRANCH_LABEL
                    else DEFAULT_BRANCH_LABEL
                )
            elif preferred_branch:
                self._save_branch(preferred_branch)

        self._run_async(
            self._fetch_branch_state_sync,
            on_done=_apply_state,
            on_error=lambda _e: _apply_state(
                {
                    "current": None,
                    "branches": []
                    if raw_target == DEFAULT_BRANCH_LABEL
                    else [raw_target],
                    "default_main": "main",
                }
            ),
        )

    def _selected_branch(self):
        raw = (
            self.branch_combo.currentText().strip()
            or self._current_branch
            or DEFAULT_BRANCH_LABEL
        )
        return self._resolve_branch(raw)

    def _on_branch_selected(self, branch_name):
        if self._syncing_branches:
            return
        raw = (branch_name or "").strip()
        if not raw:
            return

        self._save_branch(raw)

        def _work():
            state = self._fetch_branch_state_sync()
            target = self._resolve_branch(raw, state)
            active = state.get("current")
            existing = state.get("branches") or []
            if active and active != target and target in existing:
                self._git_cmd(["checkout", target])
                return {"checked_out": True, "active": active}
            return {"checked_out": False, "active": active}

        def _done(info):
            if info.get("checked_out"):
                self.refresh_status()
                self.refresh_log()

        def _err(err):
            msg = (
                getattr(err, "stderr", None) or getattr(err, "stdout", None) or str(err)
            )
            QMessageBox.critical(self, t("common.error"), msg)
            self.refresh_branches()

        self._run_async(_work, on_done=_done, on_error=_err)

    def init_status_tab(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)

        left_layout = QVBoxLayout()
        left_layout.addWidget(QLabel(t("git.working_tree")))

        self.status_table = QTableWidget()
        self.status_table.verticalHeader().setVisible(False)
        self.status_table.setColumnCount(2)
        self.status_table.setHorizontalHeaderLabels(
            [t("git.col.status"), t("git.col.path")]
        )
        self.status_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.ResizeToContents
        )
        self.status_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.status_table.setStyleSheet(self.table_stylesheet())
        self.status_table.itemSelectionChanged.connect(self.load_selected_diff)
        self.status_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        left_layout.addWidget(self.status_table)

        btn_box = QHBoxLayout()
        stage_btn = QPushButton(t("git.stage_selected"))
        stage_btn.setStyleSheet(
            "background-color: #313244; color: #a6e3a1; border: none; padding: 8px; border-top-left-radius: 15px; border-bottom-left-radius: 15px;"
        )
        stage_btn.clicked.connect(self.stage_selected)

        refresh_btn = QPushButton(t("git.refresh_list"))
        refresh_btn.setStyleSheet(
            "background-color: #313244; color: #cdd6f4; border: none; padding: 8px; border-top-right-radius: 15px; border-bottom-right-radius: 15px;"
        )
        refresh_btn.clicked.connect(self.refresh_status)

        btn_box.addWidget(stage_btn)
        btn_box.addWidget(refresh_btn)
        left_layout.addLayout(btn_box)

        stage_all_btn = QPushButton(t("git.stage_all"))
        stage_all_btn.setStyleSheet(
            "background-color: #313244; color: #cdd6f4; border: none; padding: 8px; border-radius: 15px;"
        )
        stage_all_btn.clicked.connect(self.stage_all)

        left_layout.addWidget(stage_all_btn)

        left_layout.addWidget(QLabel(t("git.commit_section")))
        self.commit_input = QLineEdit()
        self.commit_input.setPlaceholderText(t("git.commit_placeholder"))
        self.commit_input.setStyleSheet(
            "background-color: #19191a; color: #cdd6f4; border: 1px solid #313244; padding: 6px; border-radius: 15px;"
        )
        left_layout.addWidget(self.commit_input)

        commit_btn = QPushButton(t("git.commit_btn"))
        commit_btn.setStyleSheet(
            "background-color: #89b4fa; color: #1e1e1e; font-weight: bold; border: none; padding: 6px; border-radius: 14px;"
        )
        commit_btn.clicked.connect(self.do_commit)
        left_layout.addWidget(commit_btn)

        right_layout = QVBoxLayout()
        right_layout.addWidget(QLabel(t("git.diff_preview")))
        self.diff_browser = QTextBrowser()
        self.diff_browser.setStyleSheet(theme.diff_browser)
        right_layout.addWidget(self.diff_browser)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        w1, w2 = QWidget(), QWidget()
        w1.setLayout(left_layout)
        w2.setLayout(right_layout)
        splitter.addWidget(w1)
        splitter.addWidget(w2)
        splitter.setSizes([400, 350])

        layout.addWidget(splitter)
        self.tabs.addTab(widget, t("git.tab.status"))

    def init_log_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel(t("git.commit_history")))
        self.log_browser = QTextBrowser()
        self.log_browser.setStyleSheet(
            "background-color: #141415; color: #cdd6f4; border: none; font-family: Consolas; font-size: 12px; border-radius: 15px;"
        )
        layout.addWidget(self.log_browser)

        log_btn = QPushButton(t("git.refresh_log"))
        log_btn.setStyleSheet(
            "background-color: #313244; color: #cdd6f4; border: none; padding: 6px; border-radius: 14px;"
        )
        log_btn.clicked.connect(self.refresh_log)
        layout.addWidget(log_btn)

        self.tabs.addTab(widget, t("git.tab.history"))
        self.refresh_log()

    def init_remote_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel(t("git.remote_header")))

        form_layout = QVBoxLayout()
        form2_layout = QHBoxLayout()
        self.remote_url_input = QLineEdit()
        self.remote_url_input.setPlaceholderText(t("git.remote_placeholder"))
        self.remote_url_input.setStyleSheet(
            "background-color: #19191a; color: #cdd6f4; border: 1px solid #313244; padding: 6px; border-radius: 15px;"
        )

        init_repo_btn = QPushButton(t("git.init_remote"))
        init_repo_btn.setStyleSheet(
            "background-color: #313244; color: #89b4fa; border: none; padding: 8px; border-top-left-radius: 15px; border-bottom-left-radius: 15px;"
        )
        init_repo_btn.clicked.connect(self.set_remote_repo)
        clone_repo_btn = QPushButton(t("git.clone_repo"))
        clone_repo_btn.setStyleSheet(
            "background-color: #313244; color: #89b4fa; border: none; padding: 8px; border-top-right-radius: 15px; border-bottom-right-radius: 15px;"
        )
        clone_repo_btn.clicked.connect(self.clone_git_repo)

        form_layout.addWidget(QLabel(t("git.remote_url")))
        form_layout.addWidget(self.remote_url_input)
        form2_layout.addWidget(init_repo_btn)
        form2_layout.addWidget(clone_repo_btn)
        form_layout.addLayout(form2_layout)
        form_layout.addSpacing(15)

        sync_box = QHBoxLayout()
        sync_box.setSpacing(6)

        self.branch_combo = PillBranchComboBox()
        self.branch_combo.setEditable(True)
        self.branch_combo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.branch_combo.addItem(DEFAULT_BRANCH_LABEL)
        self.branch_combo.setStyleSheet(
            """
            QComboBox {
                background-color: #19191a;
                color: #cdd6f4;
                border: 2px solid #313244;
                padding: 6px 32px 6px 12px;
                border-radius: 15px;
            }
            QComboBox[popupOpen="true"] {
                border-bottom-left-radius: 0px;
                border-bottom-right-radius: 0px;
                border-bottom: none;
            }
            QComboBox QLineEdit {
                background: transparent;
                color: #cdd6f4;
                border: none;
                padding: 0px;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 28px;
                border: none;
                border-top-right-radius: 13px;
                border-bottom-right-radius: 13px;
                background-color: transparent;
            }
            QComboBox[popupOpen="true"]::drop-down {
                border-bottom-right-radius: 0px;
            }
            QComboBox::drop-down:hover {
                background-color: #313244;
            }
            QComboBox::down-arrow {
                image: none;
                width: 0px;
                height: 0px;
            }
            QComboBox QAbstractItemView {
                background-color: #19191a;
                color: #cdd6f4;
                border: 2px solid #313244;
                border-top: 1px solid #313244;
                border-radius: 0px;
                padding: 4px;
                outline: none;
            }
            QComboBox QAbstractItemView::item {
                padding: 6px 10px;
                border-radius: 10px;
                margin: 1px 0px;
            }
            QComboBox QAbstractItemView::item:selected,
            QComboBox QAbstractItemView::item:hover {
                background-color: #313244;
                color: #cdd6f4;
            }
            """
        )
        self.branch_combo.currentTextChanged.connect(self._on_branch_selected)

        pull_btn = QPushButton(t("git.pull"))
        pull_btn.setStyleSheet(
            "background-color: #313244; color: #89b4fa; border: 3px solid #313244; padding: 6px 10px; border-top-left-radius: 15px; border-bottom-left-radius: 15px;"
        )
        pull_btn.clicked.connect(self.do_pull)

        push_btn = QPushButton(t("git.push"))
        push_btn.setStyleSheet(
            "background-color: #89b4fa; color: #1e1e1e; font-weight: bold; border: 2px solid #89b4fa; padding: 6px 10px; border-top-right-radius: 15px; border-bottom-right-radius: 15px;"
        )
        push_btn.clicked.connect(self.do_push)

        sync_box.addWidget(QLabel(t("git.branch")))
        sync_box.addWidget(self.branch_combo, 1)
        sync_box.addWidget(pull_btn)
        sync_box.addWidget(push_btn)

        form_layout.addLayout(sync_box)
        form_layout.addStretch()
        layout.addLayout(form_layout)
        self.tabs.addTab(widget, t("git.tab.remote"))

    def table_stylesheet(self):
        return theme.table

    def refresh_status(self):
        self.status_table.setRowCount(0)

        def _work():
            res = self._git_cmd(["status", "--porcelain"])
            parsed = []
            for line in res.stdout.strip().splitlines():
                if not line.strip():
                    continue
                parts = line.strip().split(maxsplit=1)
                if len(parts) < 2:
                    continue
                parsed.append((parts[0], parts[1].strip('"')))
            return parsed

        def _done(rows):
            self.status_table.setRowCount(0)
            for row, (status_code, filepath) in enumerate(rows):
                self.status_table.insertRow(row)
                s_item = QTableWidgetItem(status_code)
                s_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if "M" in status_code:
                    s_item.setForeground(QColor("#fab387"))
                elif "??" in status_code:
                    s_item.setForeground(QColor("#a6e3a1"))
                elif "A" in status_code:
                    s_item.setForeground(QColor("#89b4fa"))
                elif "D" in status_code:
                    s_item.setForeground(QColor("#f38ba8"))

                self.status_table.setItem(row, 0, s_item)
                self.status_table.setItem(row, 1, QTableWidgetItem(filepath))

        def _err(e):
            print(e)
            QMessageBox.critical(self, t("common.error"), str(e))

        self._run_async(_work, on_done=_done, on_error=_err)

    def load_selected_diff(self):
        items = self.status_table.selectedItems()
        if not items:
            return
        filepath = self.status_table.item(items[0].row(), 1).text()

        def _work():
            res = self._git_cmd(["diff", "--", filepath])
            diff_text = (
                res.stdout.strip()
                or self._git_cmd(["diff", "--cached", "--", filepath]).stdout.strip()
            )
            return diff_text

        def _done(diff_text):
            if not diff_text:
                diff_text = t("git.no_diff")

            formatted = []
            for line in diff_text.splitlines():
                safe = html.escape(line)
                if line.startswith("+") and not line.startswith("+++"):
                    formatted.append(f'<font color="#a6e3a1">{safe}</font>')
                elif line.startswith("-") and not line.startswith("---"):
                    formatted.append(f'<font color="#f38ba8">{safe}</font>')
                elif line.startswith("@@"):
                    formatted.append(f'<font color="#cba6f7"><b>{safe}</b></font>')
                else:
                    formatted.append(f'<font color="#cdd6f4">{safe}</font>')
            self.diff_browser.setHtml(f"<pre>{'<br>'.join(formatted)}</pre>")

        self._run_async(
            _work,
            on_done=_done,
            on_error=lambda e: self.diff_browser.setPlainText(str(e)),
        )

    def stage_selected(self):
        items = self.status_table.selectedItems()
        if not items:
            return
        filepath = self.status_table.item(items[0].row(), 1).text()
        self._run_async(
            lambda: self._git_cmd(["add", filepath]),
            on_done=lambda _r: self.refresh_status(),
        )

    def stage_all(self):
        self._run_async(
            lambda: self._git_cmd(["add", "."]),
            on_done=lambda _r: self.refresh_status(),
        )

    def do_commit(self):
        msg = self.commit_input.text().strip()
        if not msg:
            QMessageBox.warning(
                self, t("git.commit_msg_req.title"), t("git.commit_msg_req.body")
            )
            return

        def _done(_r):
            self.commit_input.clear()
            self.refresh_status()
            self.refresh_log()
            self.refresh_branches()
            QMessageBox.information(self, t("common.success"), t("git.commit_ok"))

        self._run_async(
            lambda: self._git_cmd(["commit", "-m", msg]),
            on_done=_done,
        )

    def refresh_log(self):
        def _work():
            res = self._git_cmd(["log", "-n", "30", "--pretty=format:%h%x1f%s"])
            return [line for line in res.stdout.splitlines() if line.strip()]

        def _done(lines):
            if not lines:
                self.log_browser.setPlainText(t("git.no_commits"))
                return

            entries = []
            for idx, line in enumerate(lines):
                parts = line.split("\x1f", 1)
                short_hash = html.escape(parts[0])
                subject = html.escape(parts[1] if len(parts) > 1 else "")

                if idx == 0:
                    entries.append(
                        f'<div style="margin-bottom: 6px;">'
                        f'<span style="color: #a6e3a1; font-size: 20px; font-weight: bold;">{short_hash}</span> '
                        f'<span style="color: #e6f4ea; font-size: 20px; font-weight: bold;">{subject}</span>'
                        f"</div>"
                    )
                else:
                    entries.append(
                        f'<div style="margin-bottom: 3px;">'
                        f'<span style="color: #cba6f7; font-size: 13px;">{short_hash}</span> '
                        f'<span style="color: #cdd6f4; font-size: 13px;">{subject}</span>'
                        f"</div>"
                    )

            self.log_browser.setHtml("".join(entries))

        def _err(e):
            if isinstance(e, subprocess.CalledProcessError):
                self.log_browser.setPlainText(t("git.not_repo"))
            else:
                self.log_browser.setPlainText(str(e))

        self._run_async(_work, on_done=_done, on_error=_err)

    def set_remote_repo(self):
        url = self.remote_url_input.text().strip()
        if not url:
            return

        def _work():
            self._git_cmd(["init"])
            self._git_cmd(["remote", "add", "origin", url])

        def _done(_r):
            self.refresh_branches()
            QMessageBox.information(self, t("common.success"), t("git.remote_added"))

        self._run_async(_work, on_done=_done)

    def clone_git_repo(self):
        url = self.remote_url_input.text().strip()
        if not url:
            return

        def _done(_r):
            self.refresh_branches()
            QMessageBox.information(self, t("common.success"), t("git.cloned"))

        self._run_async(
            lambda: self._git_cmd(["clone", url]),
            on_done=_done,
        )

    def do_pull(self):
        raw = (
            self.branch_combo.currentText().strip()
            or self._current_branch
            or DEFAULT_BRANCH_LABEL
        )
        self._save_branch(raw)

        def _work():
            state = self._fetch_branch_state_sync()
            branch = self._resolve_branch(raw, state)
            self._git_cmd(["pull", "origin", branch])
            return branch

        def _done(_branch):
            QMessageBox.information(self, t("common.success"), t("git.pulled"))
            self.refresh_log()
            self.refresh_branches()

        self._run_async(_work, on_done=_done)

    def do_push(self):
        raw = (
            self.branch_combo.currentText().strip()
            or self._current_branch
            or DEFAULT_BRANCH_LABEL
        )
        self._save_branch(raw)

        def _work():
            state = self._fetch_branch_state_sync()
            branch = self._resolve_branch(raw, state)
            self._git_cmd(["push", "origin", branch])
            return branch

        def _done(branch):
            self.refresh_branches()
            QMessageBox.information(
                self, t("common.success"), t("git.pushed", branch=branch)
            )

        self._run_async(_work, on_done=_done)


def open_git_manager(parent_window=None):
    current_path = None
    if parent_window:
        if (
            hasattr(parent_window, "get_project_root")
            and parent_window.get_project_root()
        ):
            current_path = parent_window.get_project_root()
        elif hasattr(parent_window, "get_current_path"):
            current_path = parent_window.get_current_path()

    if current_path and os.path.isfile(current_path):
        current_path = os.path.dirname(current_path)

    if not current_path or not os.path.exists(current_path):
        current_path = QFileDialog.getExistingDirectory(
            parent_window, t("dialog.open_folder"), str(Path.home())
        )
        if not current_path:
            return

    dlg = GitManagerDialog(current_path, parent_window)
    dlg.exec()
