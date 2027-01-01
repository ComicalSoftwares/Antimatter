import html
import json
import os
import platform
import re
import subprocess
import urllib.request
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QGraphicsColorizeEffect,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

import theme
from i18n import t

CURRENT_VERSION = "2.2 | BETA"
BASE_DIR = Path(__file__).resolve().parent
_ACTIVE_WORKERS = set()


class _TaskWorker(QThread):
    completed = pyqtSignal(object, object)

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def run(self):
        try:
            result = self._fn()
            self.completed.emit(result, None)
        except Exception as exc:
            self.completed.emit(None, exc)


def _run_bg(fn, on_done=None, on_error=None):
    worker = _TaskWorker(fn)
    _ACTIVE_WORKERS.add(worker)

    def _handle(result, err):
        _ACTIVE_WORKERS.discard(worker)
        worker.deleteLater()
        if err is not None:
            if on_error:
                on_error(err)
            else:
                QMessageBox.critical(None, t("common.error"), str(err))
        elif on_done:
            on_done(result)

    worker.completed.connect(_handle)
    worker.start()


def project():
    folder = QFileDialog.getExistingDirectory(None, t("util.venv.choose"))
    if not folder:
        QMessageBox.critical(None, t("common.error"), t("util.venv.err_dir"))
        return

    print(f"Folder: {folder}")
    py_bin = "python" if platform.system() == "Windows" else "python3"

    def _work():
        subprocess.run([py_bin, "-m", "venv", ".venv"], cwd=folder, check=True)

    _run_bg(
        _work,
        on_done=lambda _r: QMessageBox.information(
            None, t("util.venv.done_title"), t("util.venv.done_body")
        ),
        on_error=lambda e: QMessageBox.critical(
            None, t("common.error"), t("util.venv.err_cmd", err=e)
        ),
    )


def docs():
    import webbrowser

    webbrowser.open(
        "https://comicalsoftwares.github.io/Antimatter/#docs/Quick-Start-Guide"
    )


def update():
    import webbrowser

    update_url = (
        "https://api.github.com/repos/ComicalSoftwares/Antimatter/releases/latest"
    )

    def _fetch():
        with urllib.request.urlopen(update_url, timeout=10) as resp:
            return resp.status, json.load(resp)

    def _on_done(payload):
        status, data = payload
        if status != 200:
            QMessageBox.critical(
                None,
                t("util.update.title"),
                t("util.update.http_err", status=status),
            )
            return

        latest_tag = data.get("tag_name") or data.get("name") or ""
        latest_version_nums = re.findall(r"\d+", latest_tag)
        current_version_nums = re.findall(r"\d+", CURRENT_VERSION)

        def cmp_ver(a_list, b_list):
            a = [int(x) for x in a_list]
            b = [int(x) for x in b_list]
            L = max(len(a), len(b))
            a += [0] * (L - len(a))
            b += [0] * (L - len(b))
            if a == b:
                return 0
            return 1 if a > b else -1

        if not latest_version_nums:
            res = QMessageBox.question(
                None, t("util.update.fail_title"), t("util.update.fallback_q")
            )
            if res == QMessageBox.StandardButton.Yes:
                webbrowser.open(
                    data.get(
                        "html_url", "https://github.com/ComicalSoftwares/Antimatter"
                    )
                )
            return

        compare = cmp_ver(latest_version_nums, current_version_nums)
        if compare <= 0:
            QMessageBox.information(
                None, t("util.update.title"), t("util.update.up_to_date")
            )
        else:
            release_name = data.get("name") or latest_tag
            QMessageBox.information(
                None,
                t("util.update.avail_title"),
                t("util.update.avail_body", ver=release_name),
            )

    _run_bg(
        _fetch,
        on_done=_on_done,
        on_error=lambda e: QMessageBox.critical(
            None, t("util.update.fail_title"), t("util.update.fail_body", err=e)
        ),
    )


def about_window(content, is_html=False):
    import webbrowser

    dlg = QDialog()
    dlg.resize(650, 550)
    dlg.setWindowTitle(t("util.about.title"))
    dlg.setStyleSheet("background-color: #363636; color: purple;")
    layout = QVBoxLayout(dlg)
    icon_path = str(BASE_DIR / "AppIcon.png")
    if os.path.exists(icon_path):
        dlg.setWindowIcon(QIcon(icon_path))
    logo_label = QLabel()
    if os.path.exists(icon_path):
        pixmap = QPixmap(icon_path).scaled(
            130,
            130,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        logo_label.setPixmap(pixmap)
        effect = QGraphicsColorizeEffect(logo_label)
        effect.setColor(QColor("#363636"))
        effect.setStrength(0)
        logo_label.setGraphicsEffect(effect)
    logo_label.setStyleSheet("background: transparent;")
    logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    btn1 = QPushButton(t("common.close"), dlg)
    btn1.setStyleSheet(theme.btn)
    btn2 = QPushButton(t("util.about.repo"), dlg)
    btn2.setStyleSheet(theme.btn)
    title_label = QLabel("Comical Antimatter")
    title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    title_label.setStyleSheet(
        "color: white; font-family: 'Consolas', 'Cantarell'; font-size: 30px; font-weight: bold; background: transparent;"
    )
    footer_label = QLabel(f"v.{CURRENT_VERSION}")
    footer_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    footer_label.setStyleSheet(
        "color: #8a79a3; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;"
    )
    footer_label2 = QLabel(t("util.about.license"))
    footer_label2.setAlignment(Qt.AlignmentFlag.AlignCenter)
    footer_label2.setStyleSheet(
        "color: white; font-family: 'Consolas', 'Cantarell'; font-size: 13px; background: transparent;"
    )
    about_text = QTextBrowser(dlg)
    if is_html:
        about_text.setHtml(content)
    else:
        about_text.setPlainText(content)

    about_text.setReadOnly(True)
    about_text.setStyleSheet(
        "background-color: #19191a; border-radius: 15px; font-family: 'Consolas', 'Cantarell'; font-size: 15px; color: #cdd6f4;"
    )
    btn1.clicked.connect(dlg.accept)
    btn2.clicked.connect(
        lambda: webbrowser.open("https://github.com/ComicalSoftwares/Antimatter/")
    )
    layout.addWidget(logo_label)
    layout.addWidget(title_label)
    layout.addWidget(footer_label)
    layout.addWidget(footer_label2)
    layout.addWidget(about_text)
    for btn in (btn2, btn1):
        btn.setFixedWidth(440)
        layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignHCenter)
    dlg.exec()


def about():
    info = str(BASE_DIR / "about.txt")
    try:
        with open(info, "r", encoding="utf-8") as f:
            content = f.read()

        formatted_lines = []
        for line in content.splitlines():
            safe_line = html.escape(line)

            if line.startswith("D"):
                formatted_lines.append(
                    f'<font color="#a6e3a1"><b>{t("util.about.dev")}</b></font> {safe_line[1:]}'
                )
            elif line.startswith("C"):
                formatted_lines.append(
                    f'<font color="#a6e3a1"><b>{t("util.about.contrib")}</b></font> {safe_line[1:]}'
                )
            elif line.startswith("T"):
                formatted_lines.append(
                    f'<font color="#f38ba8"><b>{t("util.about.trans")}</b></font> {safe_line[1:]}'
                )
            else:
                formatted_lines.append(f'<font color="#cdd6f4">{safe_line}</font>')

        html_body = (
            f"<pre style='font-family: Consolas;'>{'<br>'.join(formatted_lines)}</pre>"
        )
        about_window(html_body, is_html=True)
    except Exception as e:
        about_window(str(e))
