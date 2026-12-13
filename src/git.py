from pathlib import Path
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QPushButton,
    QLineEdit,
    QLabel,
    QMessageBox,
    QHeaderView,
    QSplitter,
    QFileDialog,
)
from PyQt6.QtCore import Qt, QDir
from PyQt6.QtGui import QColor
from i18n import t
import theme
import subprocess
import os
import html

BASE_DIR = Path(__file__).resolve().parent
ICON_PATH = str(BASE_DIR / "AppIcon.png")


class GitManagerDialog(QDialog):
    def __init__(self, project_dir=None, parent=None):
        super().__init__(parent)
        self.project_dir = project_dir or os.getcwd()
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

        self.refresh_status()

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

        self.branch_input = QLineEdit("main")
        self.branch_input.setStyleSheet(
            "background-color: #19191a; color: #cdd6f4; border: 2px solid #313244; padding: 6px; border-top-left-radius: 15px; border-bottom-left-radius: 15px;"
        )

        pull_btn = QPushButton(t("git.pull"))
        pull_btn.setStyleSheet(
            "background-color: #313244; color: #89b4fa; border: 1px solid #313244; padding: 8px; border-radius: none;"
        )
        pull_btn.clicked.connect(self.do_pull)

        push_btn = QPushButton(t("git.push"))
        push_btn.setStyleSheet(
            "background-color: #89b4fa; color: #1e1e1e; font-weight: bold; border: none; padding: 8px; border-top-right-radius: 15px; border-bottom-right-radius: 15px;"
        )
        push_btn.clicked.connect(self.do_push)

        sync_box.addWidget(QLabel(t("git.branch")))
        sync_box.addWidget(self.branch_input)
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
        try:
            res = subprocess.run(
                "git status --porcelain",
                cwd=self.project_dir,
                shell=True,
                text=True,
                check=True,
                capture_output=True,
            )
            lines = res.stdout.strip().splitlines()
            row = 0
            for line in lines:
                if not line.strip():
                    continue
                parts = line.strip().split(maxsplit=1)
                if len(parts) < 2:
                    continue

                status_code = parts[0]
                filepath = parts[1].strip('"')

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
                row += 1
        except Exception as e:
            print(e)
            QMessageBox.critical(self, t("common.error"), str(e))

    def load_selected_diff(self):
        items = self.status_table.selectedItems()
        if not items:
            return
        filepath = self.status_table.item(items[0].row(), 1).text()
        try:
            res = subprocess.run(
                ["git", "diff", "--", filepath],
                cwd=self.project_dir,
                check=True,
                text=True,
                capture_output=True,
            )
            diff_text = (
                res.stdout.strip()
                or subprocess.run(
                    ["git", "diff", "--cached", "--", filepath],
                    cwd=self.project_dir,
                    check=True,
                    text=True,
                    capture_output=True,
                ).stdout.strip()
            )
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
        except Exception as e:
            self.diff_browser.setPlainText(str(e))

    def stage_selected(self):
        items = self.status_table.selectedItems()
        if not items:
            return
        filepath = self.status_table.item(items[0].row(), 1).text()
        try:
            subprocess.run(
                ["git", "add", filepath],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            self.refresh_status()
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )

    def stage_all(self):
        try:
            subprocess.run(
                ["git", "add", "."],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            self.refresh_status()
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )

    def do_commit(self):
        msg = self.commit_input.text().strip()
        if not msg:
            QMessageBox.warning(
                self, t("git.commit_msg_req.title"), t("git.commit_msg_req.body")
            )
            return
        try:
            subprocess.run(
                ["git", "commit", "-m", msg],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            self.commit_input.clear()
            self.refresh_status()
            self.refresh_log()
            QMessageBox.information(self, t("common.success"), t("git.commit_ok"))
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )

    def refresh_log(self):
        try:
            res = subprocess.run(
                ["git", "log", "-n", "30", "--pretty=format:%h%x1f%s"],
                cwd=self.project_dir,
                text=True,
                capture_output=True,
                check=True,
            )
            lines = [line for line in res.stdout.splitlines() if line.strip()]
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
        except subprocess.CalledProcessError:
            self.log_browser.setPlainText(t("git.not_repo"))
        except Exception as e:
            self.log_browser.setPlainText(str(e))

    def set_remote_repo(self):
        url = self.remote_url_input.text().strip()
        if not url:
            return
        try:
            subprocess.run(
                ["git", "init"],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ["git", "remote", "add", "origin", url],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            QMessageBox.information(self, t("common.success"), t("git.remote_added"))
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )

    def clone_git_repo(self):
        url = self.remote_url_input.text().strip()
        if not url:
            return
        try:
            subprocess.run(
                ["git", "clone", url],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            QMessageBox.information(self, t("common.success"), t("git.cloned"))
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )

    def do_pull(self):
        branch = self.branch_input.text().strip() or "main"
        try:
            subprocess.run(
                ["git", "pull", "origin", branch],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            QMessageBox.information(self, t("common.success"), t("git.pulled"))
            self.refresh_log()
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )

    def do_push(self):
        branch = self.branch_input.text().strip() or "main"
        try:
            subprocess.run(
                ["git", "push", "origin", branch],
                cwd=self.project_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            QMessageBox.information(
                self, t("common.success"), t("git.pushed", branch=branch)
            )
        except subprocess.CalledProcessError as e:
            QMessageBox.critical(
                self, t("common.error"), e.stderr or e.stdout or str(e)
            )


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
            parent_window, t("dialog.open_folder"), QDir.homePath()
        )
        if not current_path:
            return

    dlg = GitManagerDialog(current_path, parent_window)
    dlg.exec()
